from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill


HOJA_REPORTE = "RESUMEN"
FILA_INICIAL = 4
COLUMNAS = [
    "APV",
    "Piso",
    "Leads Marca",
    "Leads MKT",
    "Calle",
    "Evento",
    "Fan Page",
    "Plazas",
    "Llamada",
    "Citas",
    "Demos",
]

DETALLES = {
    "Piso": "PISO",
    "Leads Marca": "LEADS MARCA",
    "Leads MKT": "LEADS MKT",
    "Calle": "CALLE",
    "Evento": "EVENTO",
    "Fan Page": "FAN PAGE",
    "Plazas": "PLAZAS",
    "Llamada": "LLAMADA",
}


def _limpiar_area_reporte(hoja) -> None:
    for fila in range(FILA_INICIAL, hoja.max_row + 1):
        for columna in range(1, len(COLUMNAS) + 1):
            hoja.cell(fila, columna).value = None


def _escribir_fila_gerente(hoja, fila: int, gerente: str) -> None:
    relleno = PatternFill("solid", fgColor="000000")
    fuente = Font(color="FFFFFF", bold=True)

    for columna in range(1, len(COLUMNAS) + 1):
        celda = hoja.cell(fila, columna)
        celda.value = gerente if columna == 1 else None
        celda.fill = relleno
        celda.font = fuente
        celda.alignment = Alignment(horizontal="left", vertical="center")


def _escribir_fila_asesor(hoja, fila: int, registro: dict) -> None:
    for columna, nombre in enumerate(COLUMNAS, start=1):
        hoja.cell(fila, columna).value = registro.get(nombre, 0)


def _escribir_total(hoja, fila: int, primera_fila_datos: int) -> None:
    relleno = PatternFill("solid", fgColor="000000")
    fuente = Font(color="FFFFFF", bold=True)

    for columna in range(1, len(COLUMNAS) + 1):
        celda = hoja.cell(fila, columna)
        celda.fill = relleno
        celda.font = fuente

        if columna == 1:
            celda.value = "TOTAL GENERAL"
            celda.alignment = Alignment(horizontal="left", vertical="center")
        else:
            letra = celda.column_letter
            celda.value = f"=SUM({letra}{primera_fila_datos}:{letra}{fila - 1})"



def _crear_hoja_detalle(libro, nombre_hoja, dataframe) -> None:


    if nombre_hoja in libro.sheetnames:
        del libro[nombre_hoja]

    hoja = libro.create_sheet(nombre_hoja)

    if dataframe.empty:
        hoja["A1"] = "Sin registros"
        return


    for columna, nombre_columna in enumerate(dataframe.columns, start=1):
        celda = hoja.cell(1, columna)
        celda.value = nombre_columna
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="000000")
        celda.alignment = Alignment(
            horizontal="center",
            vertical="center"
        )

    for fila, registro in enumerate(
        dataframe.itertuples(index=False, name=None),
        start=2
    ):
        for columna, valor in enumerate(registro, start=1):
            hoja.cell(fila, columna).value = valor


    hoja.auto_filter.ref = hoja.dimensions

    hoja.freeze_panes = "A2"

 
    for columna in hoja.columns:
        letra = columna[0].column_letter

        maximo = max(
            len(str(celda.value)) if celda.value is not None else 0
            for celda in columna
        )

        hoja.column_dimensions[letra].width = min(
            max(maximo + 2, 12),
            40
        )


def obtener_plantilla(brand: str = "mg") -> Path:
    """Devuelve la plantilla de reporte de la marca seleccionada."""
    raiz_proyecto = Path(__file__).resolve().parent.parent
    plantillas = {"mg": "template MG.xlsx", "jetour": "template JETOUR.xlsx"}
    try:
        ruta_template = raiz_proyecto / "templates" / plantillas[brand.lower()]
    except KeyError as error:
        raise ValueError("La marca seleccionada no tiene una plantilla de reporte.") from error
    if not ruta_template.is_file():
        raise FileNotFoundError(f"No se encontró la plantilla de reporte para {brand}.")
    return ruta_template


def exportar_excel(tabla, datos, destino: Path, brand: str = "mg") -> Path:
    """Rellena el template de reporte agrupando asesores por gerente."""

    ruta_template = obtener_plantilla(brand)
    libro = load_workbook(ruta_template)
    hoja = libro[HOJA_REPORTE]

    _limpiar_area_reporte(hoja)
    hoja["A2"] = None

    fila = FILA_INICIAL
    primera_fila_datos = fila

    tabla_ordenada = tabla.sort_values(
        by=["Agencia", "Gerente", "APV"],
        na_position="last"
    )

    for (agencia, gerente), asesores in tabla_ordenada.groupby(
        ["Agencia", "Gerente"],
        dropna=False,
        sort=False
    ):

        nombre_gerente = (
            gerente
            if isinstance(gerente, str) and gerente.strip()
            else "Sin gerente"
        )

        _escribir_fila_gerente(
            hoja,
            fila,
            f"{agencia} - {nombre_gerente}"
        )

        fila += 1

        for registro in asesores.to_dict(orient="records"):
            _escribir_fila_asesor(
                hoja,
                fila,
                registro
            )
            fila += 1

    _escribir_total(
        hoja,
        fila,
        primera_fila_datos
    )

    # ======================================================
    # HOJAS DE DETALLE - FUENTES
    # ======================================================

    fuentes = datos.get("fuentes")

    if fuentes is not None and not fuentes.empty:

        for nombre_hoja, clasificacion in DETALLES.items():

            detalle = fuentes[
                fuentes["Clasificacion"] == clasificacion
            ].copy()

            _crear_hoja_detalle(
                libro,
                f"Detalle {nombre_hoja}",
                detalle
            )

    # ======================================================
    # HOJA DE DETALLE - CITAS
    # ======================================================

    citas = datos.get("citas")

    if citas is not None and not citas.empty:

        detalle_citas = citas[
            citas["Estatus"]
            .fillna("")
            .astype(str)
            .str.upper()
            .eq("ASISTIO")
        ].copy()

        _crear_hoja_detalle(
            libro,
            "Detalle Citas",
            detalle_citas
        )

    # ======================================================
    # HOJA DE DETALLE - DEMOS
    # ======================================================

    demos = datos.get("demos")

    if demos is not None and not demos.empty:

        detalle_demos = demos[
            demos["Estatus"]
            .fillna("")
            .astype(str)
            .str.upper()
            .eq("ASISTIO")
        ].copy()

        _crear_hoja_detalle(
            libro,
            "Detalle Demos",
            detalle_demos
        )

    # ======================================================
    # GUARDAR
    # ======================================================

    destino.parent.mkdir(parents=True, exist_ok=True)

    libro.save(destino)

    return destino
