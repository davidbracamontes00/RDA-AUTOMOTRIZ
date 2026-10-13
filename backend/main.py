from __future__ import annotations

import logging
import os
import re
import time
import uuid
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.exportar_excel import exportar_excel
from backend.procesador import (
    ARCHIVO_CITAS,
    ARCHIVO_DEMOS,
    ARCHIVO_FUENTES,
    procesar,
    procesar_performance,
)

APP_NAME = "Reporte de Afluencia MG"
APP_VERSION = "5.0"
APP_DESCRIPTION = "Backend del Reporte de Afluencia MG"

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
ASSETS_DIR = ROOT_DIR / "assets"
TEMPLATES_DIR = ROOT_DIR / "templates"
OUTPUT_DIR = Path(os.environ.get("RDA_REPORTS_DIR", ROOT_DIR / "output" / "reportes")).expanduser().resolve()
LOG_DIR = Path(os.environ.get("RDA_LOG_DIR", ROOT_DIR / "logs")).expanduser().resolve()
MAX_UPLOAD_MB = int(os.environ.get("RDA_MAX_UPLOAD_MB", "25"))
MAX_REQUEST_BYTES = MAX_UPLOAD_MB * 1024 * 1024 * 4 + 2 * 1024 * 1024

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
            content={"success": False, "message": f"El tamaño total de los archivos no puede superar {MAX_UPLOAD_MB * 4} MB."},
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
    if total_size > MAX_UPLOAD_MB * 4 * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"La carga total no puede superar {MAX_UPLOAD_MB * 4} MB.")


REPORT_NAME = re.compile(r"reporte_afluencia_mg_(\d{8})_(\d{6})_([a-f0-9]{32})\.xlsx\Z")


def _report_path(year: str, month: str, filename: str) -> Path:
    match = REPORT_NAME.fullmatch(filename)
    if not match or match.group(1)[:4] != year or match.group(1)[4:6] != month:
        raise HTTPException(status_code=404, detail="No se encontró el reporte solicitado.")
    target = (OUTPUT_DIR / year / month / filename).resolve()
    if not target.is_relative_to(OUTPUT_DIR) or not target.is_file():
        raise HTTPException(status_code=404, detail="No se encontró el reporte solicitado.")
    return target


@app.get("/api")
async def api_root():
    return {"application": APP_NAME, "version": APP_VERSION, "status": "running"}


@app.get("/health")
async def health():
    return {"status": "ok", "application": APP_NAME, "version": APP_VERSION}


@app.post("/process")
def process(
    request: Request,
    fuentes_1: UploadFile | None = File(None), citas_1: UploadFile | None = File(None), demos_1: UploadFile | None = File(None),
    fuentes_2: UploadFile | None = File(None), citas_2: UploadFile | None = File(None), demos_2: UploadFile | None = File(None),
    fuentes_3: UploadFile | None = File(None), citas_3: UploadFile | None = File(None), demos_3: UploadFile | None = File(None),
    agencia_1: str = Form("MG Chihuahua"), agencia_2: str = Form("MG Juárez"), agencia_3: str = Form("MG Delicias"),
    gerente_1_1: str = Form("Karina Chavarría"), gerente_1_2: str = Form("Cindy Muñoz"),
    gerente_2_1: str = Form("Alejandra Mota"), gerente_3_1: str = Form("Karina Montes"),
):
    request_id = request.state.request_id
    started = time.perf_counter()
    uploads = [fuentes_1, citas_1, demos_1, fuentes_2, citas_2, demos_2, fuentes_3, citas_3, demos_3]
    destination: Path | None = None
    logger.info("request_id=%s processing_started kind=afluencia", request_id)
    try:
        _validate_uploads(uploads)
        documentos = [
            {"agency_id": 1, "agencia": agencia_1.strip() or "MG Chihuahua", "gerentes": [gerente_1_1.strip(), gerente_1_2.strip()], ARCHIVO_FUENTES: fuentes_1, ARCHIVO_CITAS: citas_1, ARCHIVO_DEMOS: demos_1},
            {"agency_id": 2, "agencia": agencia_2.strip() or "MG Juárez", "gerentes": [gerente_2_1.strip()], ARCHIVO_FUENTES: fuentes_2, ARCHIVO_CITAS: citas_2, ARCHIVO_DEMOS: demos_2},
            {"agency_id": 3, "agencia": agencia_3.strip() or "MG Delicias", "gerentes": [gerente_3_1.strip()], ARCHIVO_FUENTES: fuentes_3, ARCHIVO_CITAS: citas_3, ARCHIVO_DEMOS: demos_3},
        ]
        resultado = procesar(documentos)
        now = datetime.now()
        filename = f"reporte_afluencia_mg_{now:%Y%m%d_%H%M%S}_{uuid.uuid4().hex}.xlsx"
        report_dir = OUTPUT_DIR / f"{now:%Y}" / f"{now:%m}"
        destination = report_dir / filename
        exportar_excel(resultado["tabla_final"], resultado, destination)
        logger.info("request_id=%s processing_completed duration_ms=%d report=%s", request_id, int((time.perf_counter() - started) * 1000), filename)
        return {
            "success": True,
            "message": "Procesamiento finalizado correctamente.",
            "excel_ready": True,
            "download_url": f"/download/{now:%Y}/{now:%m}/{filename}",
            "dashboard": resultado.get("dashboard", []),
        }
    except HTTPException:
        raise
    except ValueError:
        if destination:
            destination.unlink(missing_ok=True)
        logger.exception("request_id=%s processing_failed kind=afluencia", request_id)
        raise HTTPException(status_code=422, detail="No fue posible procesar los archivos. Revisa que correspondan al formato esperado.") from None
    except Exception:
        if destination:
            destination.unlink(missing_ok=True)
        logger.exception("request_id=%s processing_failed kind=afluencia", request_id)
        raise HTTPException(status_code=500, detail="No fue posible procesar los archivos. Intenta nuevamente o contacta al administrador.") from None


@app.post("/performance/process")
def process_performance(
    request: Request,
    performance_1: UploadFile | None = File(None), performance_2: UploadFile | None = File(None), performance_3: UploadFile | None = File(None),
    agencia_1: str = Form("CHIHUAHUA"), agencia_2: str = Form("JUÁREZ"), agencia_3: str = Form("DELICIAS"),
):
    request_id = request.state.request_id
    started = time.perf_counter()
    logger.info("request_id=%s processing_started kind=performance", request_id)
    try:
        _validate_uploads([performance_1, performance_2, performance_3])
        result = procesar_performance([
            {"archivo": performance_1, "agencia": agencia_1.strip() or "CHIHUAHUA"},
            {"archivo": performance_2, "agencia": agencia_2.strip() or "JUÁREZ"},
            {"archivo": performance_3, "agencia": agencia_3.strip() or "DELICIAS"},
        ])
        logger.info("request_id=%s processing_completed kind=performance duration_ms=%d", request_id, int((time.perf_counter() - started) * 1000))
        return {"success": True, **result}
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


for required in (BACKEND_DIR, FRONTEND_DIR, ASSETS_DIR, TEMPLATES_DIR):
    if not required.is_dir():
        raise FileNotFoundError(f"No existe un directorio requerido por la aplicación: {required.name}")

app.mount("/assets", StaticFiles(directory=ASSETS_DIR), name="assets")
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
