from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi import File, Form
from fastapi import UploadFile
from fastapi import HTTPException
from fastapi.responses import FileResponse
from backend.exportar_excel import exportar_excel
from backend.procesador import (
    procesar,
    procesar_performance,
    ARCHIVO_FUENTES,
    ARCHIVO_CITAS,
    ARCHIVO_DEMOS,
)


# ==========================================================
# INFORMACIÓN DE LA APLICACIÓN
# ==========================================================

APP_NAME = "Reporte de Afluencia MG"

APP_VERSION = "5.0"

APP_DESCRIPTION = (
    "Backend del Reporte de Afluencia MG"
)


# ==========================================================
# RUTAS DEL PROYECTO
# ==========================================================

ROOT_DIR = Path(__file__).resolve().parent.parent

BACKEND_DIR = ROOT_DIR / "backend"

FRONTEND_DIR = ROOT_DIR / "frontend"

ASSETS_DIR = ROOT_DIR / "assets"

TEMPLATES_DIR = ROOT_DIR / "templates"

OUTPUT_DIR = ROOT_DIR / "output"

ULTIMO_REPORTE: Path | None = None


# Crear carpetas necesarias

OUTPUT_DIR.mkdir(

    parents=True,

    exist_ok=True

)


# ==========================================================
# FASTAPI
# ==========================================================

app = FastAPI(

    title=APP_NAME,

    version=APP_VERSION,

    description=APP_DESCRIPTION

)


# ==========================================================
# CORS
# ==========================================================

app.add_middleware(

    CORSMiddleware,

    allow_origins=["*"],

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"]

)


# ==========================================================
# ARCHIVOS ESTÁTICOS
# ==========================================================

app.mount(

    "/assets",

    StaticFiles(

        directory=ASSETS_DIR

    ),

    name="assets"

)


# ==========================================================
# EVENTOS DE LA APLICACIÓN
# ==========================================================

@app.on_event("startup")
async def startup_event():

    print("=" * 60)
    print(f"{APP_NAME} v{APP_VERSION}")
    print("Servidor iniciado correctamente.")
    print("=" * 60)


@app.on_event("shutdown")
async def shutdown_event():

    print("=" * 60)
    print("Servidor detenido.")
    print("=" * 60)


# ==========================================================
# ENDPOINT RAÍZ
# ==========================================================

@app.get(
    "/api"
)
async def api_root():

    return {

        "application": APP_NAME,

        "version": APP_VERSION,

        "status": "running"

    }


# ==========================================================
# HEALTH CHECK
# ==========================================================

@app.get(
    "/health"
)
async def health():

    return {

        "status": "ok",

        "application": APP_NAME,

        "version": APP_VERSION

    }

# ==========================================================
# PROCESAR INFORMACIÓN
# ==========================================================

@app.post("/process")
async def process(

    fuentes_1: UploadFile | None = File(None),
    citas_1: UploadFile | None = File(None),
    demos_1: UploadFile | None = File(None),

    fuentes_2: UploadFile | None = File(None),
    citas_2: UploadFile | None = File(None),
    demos_2: UploadFile | None = File(None),

    fuentes_3: UploadFile | None = File(None),
    citas_3: UploadFile | None = File(None),
    demos_3: UploadFile | None = File(None),

    agencia_1: str = Form("MG Chihuahua"),
    agencia_2: str = Form("MG Juárez"),
    agencia_3: str = Form("MG Delicias"),

    gerente_1_1: str = Form("Karina Chavarría"),
    gerente_1_2: str = Form("Cindy Muñoz"),
    gerente_2_1: str = Form("Alejandra Mota"),
    gerente_3_1: str = Form("Karina Montes"),

):

    try:
        # ==================================================
        # PREPARAR DOCUMENTOS
        # ==================================================

        documentos = [

            {
                "agency_id": 1,
                "agencia": agencia_1.strip() or "MG Chihuahua",
                "gerentes": [gerente_1_1.strip(), gerente_1_2.strip()],

                ARCHIVO_FUENTES: fuentes_1,
                ARCHIVO_CITAS: citas_1,
                ARCHIVO_DEMOS: demos_1,
            },

            {
                "agency_id": 2,
                "agencia": agencia_2.strip() or "MG Juárez",
                "gerentes": [gerente_2_1.strip()],

                ARCHIVO_FUENTES: fuentes_2,
                ARCHIVO_CITAS: citas_2,
                ARCHIVO_DEMOS: demos_2,
            },

            {
                "agency_id": 3,
                "agencia": agencia_3.strip() or "MG Delicias",
                "gerentes": [gerente_3_1.strip()],

                ARCHIVO_FUENTES: fuentes_3,
                ARCHIVO_CITAS: citas_3,
                ARCHIVO_DEMOS: demos_3,
            }

        ]

        # ==================================================
        # PROCESAR
        # ==================================================

        resultado = procesar(documentos)

        global ULTIMO_REPORTE
        ULTIMO_REPORTE = exportar_excel(
            resultado["tabla_final"],
            resultado,
            OUTPUT_DIR / "reporte_afluencia_mg.xlsx"
        )

        return {

            "success": True,

            "message": "Procesamiento finalizado correctamente.",

            "excel_ready": True,

            "dashboard": resultado.get("dashboard", [])

        }

    except Exception as error:

        raise HTTPException(

            status_code=500,

            detail=str(error)

        )


# ==========================================================
# PERFORMANCE (INDEPENDIENTE DE AFLUENCIA)
# ==========================================================

@app.post("/performance/process")
async def process_performance(
    performance_1: UploadFile | None = File(None),
    performance_2: UploadFile | None = File(None),
    performance_3: UploadFile | None = File(None),
    agencia_1: str = Form("CHIHUAHUA"),
    agencia_2: str = Form("JUÁREZ"),
    agencia_3: str = Form("DELICIAS"),
):
    """Procesa exclusivamente los archivos de Performance."""
    try:
        resultado = procesar_performance([
            {"archivo": performance_1, "agencia": agencia_1.strip() or "CHIHUAHUA"},
            {"archivo": performance_2, "agencia": agencia_2.strip() or "JUÁREZ"},
            {"archivo": performance_3, "agencia": agencia_3.strip() or "DELICIAS"},
        ])
        return {"success": True, **resultado}
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    except Exception as error:
        raise HTTPException(status_code=500, detail=f"No fue posible procesar Performance: {error}")


# ==========================================================
# DESCARGAR EXCEL
# ==========================================================

@app.get("/download")
async def download():

    if ULTIMO_REPORTE is None or not ULTIMO_REPORTE.exists():
        raise HTTPException(
            status_code=404,
            detail="Primero debe procesar la información."
        )

    return FileResponse(
        ULTIMO_REPORTE,
        filename=ULTIMO_REPORTE.name,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

# ==========================================================
# MANEJO GLOBAL DE ERRORES
# ==========================================================

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):

    print("=" * 60)
    print("ERROR NO CONTROLADO")
    print("=" * 60)
    print(exc)
    print("=" * 60)

    return {

        "success": False,

        "message": "Ocurrió un error inesperado.",

        "detail": str(exc)

    }


# ==========================================================
# INFORMACIÓN DEL SERVIDOR
# ==========================================================

@app.get("/info")
async def info():

    return {

        "application": APP_NAME,

        "version": APP_VERSION,

        "backend": str(BACKEND_DIR),

        "frontend": str(FRONTEND_DIR),

        "assets": str(ASSETS_DIR),

        "templates": str(TEMPLATES_DIR),

        "output": str(OUTPUT_DIR)

    }


# ==========================================================
# VERIFICACIÓN DE DIRECTORIOS
# ==========================================================

def verify_directories():

    directories = [

        BACKEND_DIR,

        FRONTEND_DIR,

        ASSETS_DIR,

        OUTPUT_DIR,

        TEMPLATES_DIR

    ]

    for directory in directories:

        if not directory.exists():

            raise FileNotFoundError(

                f"No existe el directorio: {directory}"

            )


verify_directories()


app.mount(

    "/",

    StaticFiles(

        directory=FRONTEND_DIR,

        html=True

    ),

    name="frontend"

)
