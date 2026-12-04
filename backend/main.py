from __future__ import annotations

import asyncio
import logging
import json
import os
import re
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from backend.exportar_excel import exportar_excel
from backend.procesador import (
    ARCHIVO_CITAS,
    ARCHIVO_DEMOS,
    ARCHIVO_FUENTES,
    procesar,
    procesar_performance,
)

APP_NAME = "Centro de Reportes"
APP_VERSION = "5.0"
APP_DESCRIPTION = "Backend de reportes de afluencia y performance"

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
ASSETS_DIR = ROOT_DIR / "assets"
TEMPLATES_DIR = ROOT_DIR / "templates"
OUTPUT_DIR = Path(os.environ.get("RDA_REPORTS_DIR", ROOT_DIR / "output" / "reportes")).expanduser().resolve()
LOG_DIR = Path(os.environ.get("RDA_LOG_DIR", ROOT_DIR / "logs")).expanduser().resolve()
MAX_UPLOAD_MB = int(os.environ.get("RDA_MAX_UPLOAD_MB", "25"))
MAX_AGENCIES_PER_REQUEST = 12
MAX_MANAGERS_PER_AGENCY = 20
MAX_TOTAL_UPLOAD_MB = MAX_UPLOAD_MB * 3 * MAX_AGENCIES_PER_REQUEST
MAX_REQUEST_BYTES = MAX_TOTAL_UPLOAD_MB * 1024 * 1024 + 2 * 1024 * 1024
MAX_CONCURRENT_PROCESSES = max(1, int(os.environ.get("RDA_MAX_CONCURRENT_PROCESSES", "2")))
MAX_QUEUED_PROCESSES = max(0, int(os.environ.get("RDA_MAX_QUEUED_PROCESSES", "10")))
PROCESS_QUEUE_TIMEOUT_SECONDS = max(1, int(os.environ.get("RDA_PROCESS_QUEUE_TIMEOUT_SECONDS", "180")))
PROCESSING_SLOTS = asyncio.Semaphore(MAX_CONCURRENT_PROCESSES)
PROCESS_QUEUE_WAITERS = 0

for directory in (OUTPUT_DIR, LOG_DIR):
    directory.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("rda_sales")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = RotatingFileHandler(
        LOG_DIR / "rda_sales.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

app = FastAPI(title=APP_NAME, version=APP_VERSION, description=APP_DESCRIPTION)


@asynccontextmanager
async def _processing_slot(request_id: str, kind: str):
    """Limita procesamiento pesado y acota cuánto espera una solicitud."""
    global PROCESS_QUEUE_WAITERS
    queued_at = time.perf_counter()
    queued = PROCESSING_SLOTS.locked()
    if queued and PROCESS_QUEUE_WAITERS >= MAX_QUEUED_PROCESSES:
        logger.warning(
            "request_id=%s processing_queue_full kind=%s max_queued=%d",
            request_id, kind, MAX_QUEUED_PROCESSES,
        )
        raise HTTPException(
            status_code=503,
            detail="Hay demasiadas solicitudes pendientes. Tu solicitud no se procesó; vuelve a intentarlo en un momento.",
            headers={"Retry-After": "30"},
        )
    if queued:
        PROCESS_QUEUE_WAITERS += 1
    try:
        if queued:
            await asyncio.wait_for(
                PROCESSING_SLOTS.acquire(),
                timeout=PROCESS_QUEUE_TIMEOUT_SECONDS,
            )
        else:
            await PROCESSING_SLOTS.acquire()
    except asyncio.TimeoutError:
        waited_ms = int((time.perf_counter() - queued_at) * 1000)
        logger.warning(
            "request_id=%s processing_queue_timeout kind=%s waited_ms=%d",
            request_id, kind, waited_ms,
        )
        raise HTTPException(
            status_code=503,
            detail="El servidor sigue ocupado. Tu solicitud no se procesó; vuelve a intentarlo en un momento.",
            headers={"Retry-After": "30"},
        ) from None
    finally:
        if queued:
            PROCESS_QUEUE_WAITERS -= 1

    waited_ms = int((time.perf_counter() - queued_at) * 1000)
    logger.info(
        "request_id=%s processing_slot_acquired kind=%s waited_ms=%d",
        request_id, kind, waited_ms,
    )
    try:
        yield
    finally:
        PROCESSING_SLOTS.release()


async def _close_form(form, request_id: str) -> None:
    try:
        await form.close()
    except Exception:
        logger.exception("request_id=%s upload_form_close_failed", request_id)


def _remove_report_artifacts(request_id: str, *paths: Path | None) -> None:
    for path in paths:
        if path is None:
            continue
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.exception("request_id=%s report_cleanup_failed path=%s", request_id, path.name)


class RequestBodyLimitMiddleware:
    """Aplica un límite al cuerpo en streaming aunque falte Content-Length."""

    def __init__(self, app, max_bytes: int, max_total_mb: int):
        self.app = app
        self.max_bytes = max_bytes
        self.max_total_mb = max_total_mb

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not (
            scope.get("method") == "POST"
            and scope.get("path") in {"/process", "/performance/process"}
        ):
            await self.app(scope, receive, send)
            return

        received_bytes = 0
        oversized = False

        async def limited_receive():
            nonlocal received_bytes, oversized
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > self.max_bytes:
                    oversized = True
                    # Detiene el análisis multipart en cuanto se excede el límite.
                    return {"type": "http.disconnect"}
            return message

        async def guarded_send(message):
            # La aplicación puede producir una respuesta de error al detectar la
            # desconexión; se sustituye abajo por la respuesta 413 consistente.
            if not oversized:
                await send(message)

        try:
            await self.app(scope, limited_receive, guarded_send)
        except Exception:
            if not oversized:
                raise

        if oversized:
            body = json.dumps({
                "success": False,
                "message": f"El tamaño total de los archivos no puede superar {self.max_total_mb} MB.",
            }, ensure_ascii=False).encode("utf-8")
            logger.warning("rejected oversized streamed request bytes=%s", received_bytes)
            await send({
                "type": "http.response.start",
                "status": 413,
                "headers": [(b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(body)).encode("ascii"))],
            })
            await send({"type": "http.response.body", "body": body})


@app.middleware("http")
async def request_logging_and_size_limit(request: Request, call_next):
    request_id = uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    started = time.perf_counter()
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > MAX_REQUEST_BYTES:
        logger.warning("request_id=%s rejected oversized request bytes=%s", request_id, content_length)
        return JSONResponse(
            status_code=413,
            content={"success": False, "message": f"El tamaño total de los archivos no puede superar {MAX_TOTAL_UPLOAD_MB} MB."},
        )
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_id=%s method=%s path=%s status=%s duration_ms=%d",
            request_id, request.method, request.url.path, response.status_code,
            int((time.perf_counter() - started) * 1000),
        )
        return response
    except Exception:
        logger.exception("request_id=%s unhandled request error", request_id)
        raise


def _validate_uploads(files: list[UploadFile | None]) -> None:
    total_size = 0
    allowed_signatures = {".xlsx": b"PK\x03\x04", ".xls": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"}
    for upload in files:
        if upload is None:
            continue
        suffix = Path(upload.filename or "").suffix.lower()
        if suffix not in allowed_signatures:
            raise HTTPException(status_code=415, detail="Solo se permiten archivos Excel .xlsx o .xls.")
        stream = upload.file
        stream.seek(0, os.SEEK_END)
        size = stream.tell()
        stream.seek(0)
        total_size += size
        if size > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"Cada archivo debe pesar como máximo {MAX_UPLOAD_MB} MB.")
        if stream.read(len(allowed_signatures[suffix])) != allowed_signatures[suffix]:
            stream.seek(0)
            raise HTTPException(status_code=415, detail="El contenido de uno de los archivos no corresponde a su extensión.")
        stream.seek(0)
    if total_size > MAX_TOTAL_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"La carga total no puede superar {MAX_TOTAL_UPLOAD_MB} MB.")


REPORT_NAME = re.compile(r"reporte_afluencia(?:_mg)?_(\d{8})_(\d{6})_([a-f0-9]{32})\.xlsx\Z")


def _report_path(year: str, month: str, filename: str) -> Path:
    match = REPORT_NAME.fullmatch(filename)
    if not match or match.group(1)[:4] != year or match.group(1)[4:6] != month:
        raise HTTPException(status_code=404, detail="No se encontró el reporte solicitado.")
    target = (OUTPUT_DIR / year / month / filename).resolve()
    if not target.is_relative_to(OUTPUT_DIR) or not target.is_file():
        raise HTTPException(status_code=404, detail="No se encontró el reporte solicitado.")
    return target


def _parse_agencies(form) -> list[dict]:
    raw_agencies = form.get("agencies")
    if not isinstance(raw_agencies, str):
        raise HTTPException(status_code=422, detail="No se recibió la configuración de agencias.")

    try:
        agencies = json.loads(raw_agencies)
    except json.JSONDecodeError as error:
        raise HTTPException(status_code=422, detail="La configuración de agencias no es válida.") from error

    if not isinstance(agencies, list) or not agencies or len(agencies) > MAX_AGENCIES_PER_REQUEST:
        raise HTTPException(status_code=422, detail=f"Seleccione entre 1 y {MAX_AGENCIES_PER_REQUEST} agencias.")

    documents = []
    agency_ids = set()
    for agency in agencies:
        if not isinstance(agency, dict):
            raise HTTPException(status_code=422, detail="La configuración de una agencia no es válida.")
        try:
            agency_id = int(agency.get("id"))
        except (TypeError, ValueError) as error:
            raise HTTPException(status_code=422, detail="El identificador de una agencia no es válido.") from error

        name = str(agency.get("nombre", "")).strip()
        managers = agency.get("gerentes", [])
        if agency_id < 1 or agency_id in agency_ids or not name or len(name) > 100:
            raise HTTPException(status_code=422, detail="Cada agencia debe tener un nombre e identificador únicos.")
        if not isinstance(managers, list) or len(managers) > MAX_MANAGERS_PER_AGENCY:
            raise HTTPException(status_code=422, detail="La lista de gerentes no es válida.")

        normalized_managers = []
        prefixes = set()
        for manager in managers:
            if not isinstance(manager, dict):
                raise HTTPException(status_code=422, detail="La configuración de un gerente no es válida.")
            manager_name = str(manager.get("nombre", "")).strip()
            prefix = str(manager.get("inicial", "")).strip().upper()
            if not manager_name and not prefix:
                continue
            if not manager_name or len(manager_name) > 100 or len(prefix) != 1 or not prefix.isalpha() or prefix in prefixes:
                raise HTTPException(
                    status_code=422,
                    detail="Cada gerente requiere nombre e inicial única dentro de su agencia.",
                )
            prefixes.add(prefix)
            normalized_managers.append({"nombre": manager_name, "inicial": prefix})

        agency_ids.add(agency_id)
        documents.append({"agency_id": agency_id, "agencia": name, "gerentes": normalized_managers})

    return documents


def _upload_from_form(form, field_name: str) -> UploadFile | None:
    value = form.get(field_name)
    return value if getattr(value, "filename", None) else None


def _tiene_carga_completa(archivos: list[UploadFile | None]) -> bool:
    """Una agencia participa solo cuando tiene sus tres Excel seleccionados."""
    return bool(archivos) and all(archivo is not None for archivo in archivos)


@app.get("/api")
async def api_root():
    return {"application": APP_NAME, "version": APP_VERSION, "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok", "application": APP_NAME, "version": APP_VERSION}


@app.post("/process")
async def process(request: Request):
    request_id = request.state.request_id
    started = time.perf_counter()
    destination: Path | None = None
    temporary: Path | None = None
    logger.info("request_id=%s processing_started kind=afluencia", request_id)
    try:
        async with _processing_slot(request_id, "afluencia"):
            form = await request.form()
            try:
                brand = str(form.get("brand", "mg")).strip().lower()
                if brand not in {"mg", "jetour"}:
                    raise HTTPException(status_code=422, detail="La marca seleccionada no es válida.")
                documentos = _parse_agencies(form)
                uploads = []
                selected_documents = []
                for documento in documentos:
                    agency_id = documento["agency_id"]
                    files = {
                        ARCHIVO_FUENTES: _upload_from_form(form, f"fuentes_{agency_id}"),
                        ARCHIVO_CITAS: _upload_from_form(form, f"citas_{agency_id}"),
                        ARCHIVO_DEMOS: _upload_from_form(form, f"demos_{agency_id}"),
                    }
                    selected_files = list(files.values())
                    # Procesar solo agencias con el paquete completo; agencias vacías o
                    # parcialmente cargadas no intervienen en este reporte.
                    if _tiene_carga_completa(selected_files):
                        uploads.extend(selected_files)
                        selected_documents.append({**documento, **files})

                if not selected_documents:
                    raise HTTPException(status_code=422, detail="Seleccione los tres archivos de al menos una agencia.")
                _validate_uploads(uploads)
                resultado = await run_in_threadpool(procesar, selected_documents)
                now = datetime.now()
                filename = f"reporte_afluencia_{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex}.xlsx"
                report_dir = OUTPUT_DIR / f"{now:%Y}" / f"{now:%m}"
                destination = report_dir / filename
                temporary = report_dir / f".{filename}.partial.xlsx"
                await run_in_threadpool(
                    exportar_excel, resultado["tabla_final"], resultado, temporary, brand
                )
                os.replace(temporary, destination)
                logger.info("request_id=%s processing_completed duration_ms=%d report=%s", request_id, int((time.perf_counter() - started) * 1000), filename)
                return {
                    "success": True,
                    "message": "Procesamiento finalizado correctamente.",
                    "excel_ready": True,
                    "download_url": f"/download/{now:%Y}/{now:%m}/{filename}",
                    "dashboard": resultado.get("dashboard", []),
                }
            finally:
                await _close_form(form, request_id)
    except HTTPException:
        _remove_report_artifacts(request_id, temporary, destination)
        raise
    except ValueError:
        _remove_report_artifacts(request_id, temporary, destination)
        logger.exception("request_id=%s processing_failed kind=afluencia", request_id)
        raise HTTPException(status_code=422, detail="No fue posible procesar los archivos. Revisa que correspondan al formato esperado.") from None
    except Exception:
        _remove_report_artifacts(request_id, temporary, destination)
        logger.exception("request_id=%s processing_failed kind=afluencia", request_id)
        raise HTTPException(status_code=500, detail="No fue posible procesar los archivos. Intenta nuevamente o contacta al administrador.") from None


@app.post("/performance/process")
async def process_performance(request: Request):
    request_id = request.state.request_id
    started = time.perf_counter()
    logger.info("request_id=%s processing_started kind=performance", request_id)
    try:
        async with _processing_slot(request_id, "performance"):
            form = await request.form()
            try:
                agencies = _parse_agencies(form)
                documents = []
                for agency in agencies:
                    upload = _upload_from_form(form, f"performance_{agency['agency_id']}")
                    if upload:
                        documents.append({"archivo": upload, "agencia": agency["agencia"]})
                if not documents:
                    raise HTTPException(status_code=422, detail="Seleccione al menos un archivo de Performance.")
                _validate_uploads([documento["archivo"] for documento in documents])
                result = await run_in_threadpool(procesar_performance, documents)
                logger.info("request_id=%s processing_completed duration_ms=%d", request_id, int((time.perf_counter() - started) * 1000))
                return {"success": True, **result}
            finally:
                await _close_form(form, request_id)
    except HTTPException:
        raise
    except ValueError:
        logger.exception("request_id=%s processing_failed kind=performance", request_id)
        raise HTTPException(status_code=422, detail="No fue posible procesar los archivos. Revisa que correspondan al formato esperado.") from None
    except Exception:
        logger.exception("request_id=%s processing_failed kind=performance", request_id)
        raise HTTPException(status_code=500, detail="No fue posible procesar Performance. Intenta nuevamente o contacta al administrador.") from None


@app.get("/download/{year}/{month}/{filename}")
async def download(year: str, month: str, filename: str):
    path = _report_path(year, month, filename)
    return FileResponse(path, filename=filename, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.get("/info")
async def info():
    # No revelar rutas internas del servidor.
    return {"application": APP_NAME, "version": APP_VERSION, "status": "running"}


@app.get("/logo.png", include_in_schema=False)
async def logo():
    path = ROOT_DIR / "logo.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="No se encontró el logo.")
    return FileResponse(path, media_type="image/png")


for required in (BACKEND_DIR, FRONTEND_DIR, ASSETS_DIR, TEMPLATES_DIR):
    if not required.is_dir():
        raise FileNotFoundError(f"No existe un directorio requerido por la aplicación: {required.name}")

app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
app.add_middleware(
    RequestBodyLimitMiddleware,
    max_bytes=MAX_REQUEST_BYTES,
    max_total_mb=MAX_TOTAL_UPLOAD_MB,
)
