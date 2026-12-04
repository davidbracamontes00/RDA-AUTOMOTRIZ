from __future__ import annotations
import unicodedata
import pandas as pd




ENCODING = "utf-8"


TIPO_FUENTES = "fuentes"
TIPO_CITAS = "citas"
TIPO_DEMOS = "demos"
ARCHIVO_FUENTES = "archivo_fuentes"
ARCHIVO_CITAS = "archivo_citas"
ARCHIVO_DEMOS = "archivo_demos"

# ==========================================================
# COLUMNAS GENERALES
# ==========================================================

COL_AGENCIA = "Agencia"

COL_AGENCY_ID = "AgencyID"

COL_GERENTE = "Gerente"

COL_APV = "APV"

COL_APV_USUARIO = "APV_USUARIO"

COL_APV_COMPLETO = "APV_COMPLETO"


# ==========================================================
# COLUMNAS DEL ARCHIVO DE FUENTES
# ==========================================================

FUENTE_APV = "Asesor"

FUENTE_ORIGEN = "Origen"

FUENTE_FUENTE = "Fuente"

FUENTE_CAMPANA = "Campaña"

# ==========================================================
# COLUMNAS DEL ARCHIVO DE CITAS
# ==========================================================

CITA_APV = "Asesor Vendedor"

CITA_ESTATUS = "Estatus"


# ==========================================================
# COLUMNAS DEL ARCHIVO DE DEMOS
# ==========================================================

DEMO_APV = "Asesor"

DEMO_ESTATUS = "Estatus"


# ==========================================================
# ENCABEZADOS
# ==========================================================

HEADER_FUENTES = 1

HEADER_CITAS = 4

HEADER_DEMOS = 4


# ==========================================================
# LECTURA DE DOCUMENTOS
# ==========================================================

def _clave_encabezado(valor: object) -> str:
    """Compara encabezados ignorando acentos, espacios y mojibake común."""
    texto = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode("ascii")
    return "".join(caracter for caracter in texto.upper() if caracter.isalnum())


def _adaptar_encabezados(dataframe: pd.DataFrame, tipo: str) -> pd.DataFrame:
    """Crea los nombres internos esperados a partir de los encabezados exportados."""
    if dataframe.empty and not len(dataframe.columns):
        return dataframe

    claves = [_clave_encabezado(columna.split(".")[0]) for columna in dataframe.columns]
    posiciones = {}
    for indice, clave in enumerate(claves):
        posiciones.setdefault(clave, []).append(indice)

    def copiar_columna(destino: str, alias: tuple[str, ...], *, desde: int = 0) -> bool:
        for alias_key in alias:
            opciones = [pos for pos in posiciones.get(alias_key, []) if pos >= desde]
            if opciones:
                dataframe[destino] = dataframe.iloc[:, opciones[0]]
                return True
        return False

    if tipo == TIPO_FUENTES:
        # En el export actual aparecen primero bloques repetidos de DEMOS. La tabla
        # de Leads es el último bloque que contiene Asesor, Fuente y Origen juntos.
        tripletas = [
            (asesor, fuente, origen)
            for asesor in posiciones.get("ASESOR", [])
            for fuente in posiciones.get("FUENTE", [])
            for origen in posiciones.get("ORIGEN", [])
            if asesor < fuente < origen
        ]
        if tripletas:
            asesor, fuente, origen = max(tripletas, key=lambda tripleta: (tripleta[1], tripleta[0]))
            dataframe[FUENTE_APV] = dataframe.iloc[:, asesor]
            dataframe[FUENTE_FUENTE] = dataframe.iloc[:, fuente]
            dataframe[FUENTE_ORIGEN] = dataframe.iloc[:, origen]
        else:
            copiar_columna(FUENTE_APV, ("ASESOR",))
            copiar_columna(FUENTE_FUENTE, ("FUENTE",))
            copiar_columna(FUENTE_ORIGEN, ("ORIGEN",))
        copiar_columna(FUENTE_CAMPANA, ("CAMPANA", "SUBCAMPANA"))
    elif tipo == TIPO_CITAS:
        # Asesor Vendedor atribuye la cita al APV que alimenta los indicadores.
        # Se conserva Asesor Cita como compatibilidad si el export no trae vendedor.
        copiar_columna(CITA_APV, ("ASESORVENDEDOR", "ASESORCITA", "ASESOR"))
        copiar_columna(CITA_ESTATUS, ("ESTATUS",))
    elif tipo == TIPO_DEMOS:
        copiar_columna(DEMO_APV, ("ASESOR",))
        copiar_columna(DEMO_ESTATUS, ("ESTATUS",))

    return dataframe

def _leer_documento(
    archivo,
    agency_id: int,
    agencia: str,
    header: int,
    tipo: str,
) -> pd.DataFrame:
    
    if archivo is None:
        return pd.DataFrame()

    dataframe = pd.read_excel(archivo.file, header=header)
    dataframe = _adaptar_encabezados(dataframe, tipo=tipo)

    dataframe[COL_AGENCY_ID] = agency_id
    dataframe[COL_AGENCIA] = agencia

    return dataframe





# ==========================================================
# LECTURA GENERAL
# ==========================================================

def leer_archivos(documentos: list) -> dict:

    fuentes = []
    citas = []
    demos = []

    for documento in documentos:

        df = _leer_documento(
            archivo=documento[ARCHIVO_FUENTES],
            agency_id=documento["agency_id"],
            agencia=documento["agencia"],
            header=HEADER_FUENTES,
            tipo=TIPO_FUENTES,
        )

        if not df.empty:
            fuentes.append(df)

        df = _leer_documento(
            archivo=documento[ARCHIVO_CITAS],
            agency_id=documento["agency_id"],
            agencia=documento["agencia"],
            header=HEADER_CITAS,
            tipo=TIPO_CITAS,
        )

        if not df.empty:
            citas.append(df)

        df = _leer_documento(
            archivo=documento[ARCHIVO_DEMOS],
            agency_id=documento["agency_id"],
            agencia=documento["agencia"],
            header=HEADER_DEMOS,
            tipo=TIPO_DEMOS,
        )

        if not df.empty:
            demos.append(df)

    datos = {

        TIPO_FUENTES: pd.concat(fuentes, ignore_index=True) if fuentes else pd.DataFrame(),

        TIPO_CITAS: pd.concat(citas, ignore_index=True) if citas else pd.DataFrame(),

        TIPO_DEMOS: pd.concat(demos, ignore_index=True) if demos else pd.DataFrame(),

        "catalogo_apv": None,

        "tabla_final": None,

        "dashboard": None

    }

    return datos


# ==========================================================
# APV
# ==========================================================

def _separar_apv(texto: str) -> tuple[str, str]:

    if pd.isna(texto):
        return "", ""

    partes = [x.strip() for x in str(texto).split("-")]

    if len(partes) < 2:
        return texto.strip(), ""

    usuario = partes[-1]

    apv = " - ".join(partes[:-1])

    return apv, usuario


def _normalizar_clave_apv(texto: str) -> str:

    if pd.isna(texto):
        return ""

    texto = unicodedata.normalize("NFKD", str(texto))
    texto = "".join(caracter for caracter in texto if not unicodedata.combining(caracter))

    return "".join(caracter for caracter in texto.upper() if caracter.isalnum())


# ==========================================================
# GERENTE
# ==========================================================

def _obtener_gerente(
    apv: str,
    agency_id: int,
    gerentes: dict[int, list[dict[str, str]]]
) -> str:

    apv = str(apv).strip().upper()
    gerentes_agencia = gerentes.get(agency_id, [])

    # Una sola persona configurada como gerente administra toda la agencia;
    # la inicial solo se necesita para distinguir entre varios gerentes.
    if len(gerentes_agencia) == 1:
        return gerentes_agencia[0]["nombre"]

    for gerente in gerentes_agencia:
        inicial = gerente["inicial"].strip().upper()
        if apv.startswith(inicial):
            return gerente["nombre"]

    return ""

# ==========================================================
# CATÁLOGO APV
# ==========================================================

def construir_catalogo_apv(datos: dict, gerentes: dict[int, list[dict[str, str]]]) -> dict:

    citas = datos[TIPO_CITAS].copy()
    fuentes = datos[TIPO_FUENTES].copy()

    columnas = [
        COL_AGENCY_ID,
        COL_AGENCIA,
        COL_GERENTE,
        COL_APV,
        COL_APV_USUARIO,
        COL_APV_COMPLETO,
    ]

    catalogo_citas = pd.DataFrame(columns=columnas)

    if not citas.empty:
        catalogo_citas = (
            citas[
            [
                COL_AGENCY_ID,
                COL_AGENCIA,
                CITA_APV
            ]
        ]
        .rename(
            columns={
                CITA_APV: COL_APV_COMPLETO
            }
        )
        .dropna()
        .drop_duplicates()
        .sort_values(
            by=[
                COL_AGENCIA,
                COL_APV_COMPLETO
            ]
        )
        .reset_index(drop=True)
    )

        catalogo_citas[[COL_APV, COL_APV_USUARIO]] = (
            catalogo_citas[COL_APV_COMPLETO]
            .apply(_separar_apv)
            .apply(pd.Series)
        )

        catalogo_citas[COL_GERENTE] = catalogo_citas.apply(
            lambda fila: _obtener_gerente(
                fila[COL_APV],
                fila[COL_AGENCY_ID],
                gerentes
            ),
            axis=1
        )

    catalogo_fuentes = pd.DataFrame(columns=columnas)

    if not fuentes.empty:
        catalogo_fuentes = (
            fuentes[[COL_AGENCY_ID, COL_AGENCIA, FUENTE_APV]]
            .dropna()
            .drop_duplicates()
            .rename(columns={FUENTE_APV: COL_APV})
        )
        catalogo_fuentes["clave_apv"] = catalogo_fuentes[COL_APV].apply(
            _normalizar_clave_apv
        )

        claves_citas = set(
            catalogo_citas[COL_APV].apply(_normalizar_clave_apv)
        )
        catalogo_fuentes = catalogo_fuentes.loc[
            ~catalogo_fuentes["clave_apv"].isin(claves_citas)
        ].copy()
        catalogo_fuentes[COL_APV_USUARIO] = catalogo_fuentes[COL_APV]
        catalogo_fuentes[COL_APV_COMPLETO] = catalogo_fuentes[COL_APV]
        catalogo_fuentes[COL_GERENTE] = catalogo_fuentes.apply(
            lambda fila: _obtener_gerente(
                fila[COL_APV_USUARIO],
                fila[COL_AGENCY_ID],
                gerentes
            ),
            axis=1
        )
        catalogo_fuentes = catalogo_fuentes[columnas]

    catalogo = pd.concat(
        [catalogo_citas[columnas], catalogo_fuentes],
        ignore_index=True
    ).drop_duplicates(
        subset=[COL_AGENCY_ID, COL_APV]
    )

    datos["catalogo_apv"] = catalogo.sort_values(
        by=[COL_AGENCIA, COL_APV]
    ).reset_index(drop=True)

    return datos


# ==========================================================
# NORMALIZACIÓN
# ==========================================================

def _normalizar_dataframe(df: pd.DataFrame) -> pd.DataFrame:

    if df.empty:
        return df


    df.columns = (
        df.columns
        .astype(str)
        .str.strip()
    )


    columnas_texto = df.select_dtypes(include=["object"]).columns

    for columna in columnas_texto:

        df[columna] = (
            df[columna]
            .fillna("")
            .astype(str)
            .str.replace("\r", " ", regex=False)
            .str.replace("\n", " ", regex=False)
            .str.replace("\t", " ", regex=False)
            .str.replace(r"\s+", " ", regex=True)
            .str.strip()
        )

        df.loc[df[columna] == "", columna] = pd.NA



    df = df.dropna(how="all")


    df = df.reset_index(drop=True)

    return df


# ==========================================================
# NORMALIZAR DATOS
# ==========================================================

def normalizar_datos(datos: dict) -> dict:
   

    datos[TIPO_FUENTES] = _normalizar_dataframe(
        datos[TIPO_FUENTES]
    )

    datos[TIPO_CITAS] = _normalizar_dataframe(
        datos[TIPO_CITAS]
    )

    datos[TIPO_DEMOS] = _normalizar_dataframe(
        datos[TIPO_DEMOS]
    )

    datos[TIPO_FUENTES][COL_APV] = (
        datos[TIPO_FUENTES][FUENTE_APV]
    )



    datos[TIPO_CITAS][[COL_APV, COL_APV_USUARIO]] = (
        datos[TIPO_CITAS][CITA_APV]
        .apply(_separar_apv)
        .apply(pd.Series)
    )



    datos[TIPO_DEMOS][COL_APV] = (
        datos[TIPO_DEMOS][DEMO_APV]
    )

    return datos

# ==========================================================
# CLASIFICACIÓN
# ==========================================================

COL_CLASIFICACION = "Clasificacion"

CLAS_PISO = "PISO"
CLAS_LEADS_MARCA = "LEADS MARCA"
CLAS_LEADS_MKT = "LEADS MKT"
CLAS_EVENTO = "EVENTO"
CLAS_FAN_PAGE = "FAN PAGE"
CLAS_PLAZAS = "PLAZAS"
CLAS_LLAMADA = "LLAMADA"
CLAS_CALLE = "CALLE"


def _clasificar_fuentes(df: pd.DataFrame) -> pd.DataFrame:


    if df.empty:
        return df

    df[COL_CLASIFICACION] = CLAS_CALLE

    fuente = df[FUENTE_FUENTE].apply(_normalizar_clave_apv)
    origen = df[FUENTE_ORIGEN].apply(_normalizar_clave_apv)



    df.loc[
        fuente.str.startswith("7PISO"),
        COL_CLASIFICACION
    ] = CLAS_PISO

 

    df.loc[
        fuente.str.startswith("2MARCA"),
        COL_CLASIFICACION
    ] = CLAS_LEADS_MARCA


    df.loc[
        fuente.str.startswith("10FORMONLINE") |
        fuente.str.startswith("3METAINTEGRACIONES"),
        COL_CLASIFICACION
    ] = CLAS_LEADS_MKT



    df.loc[
        fuente.str.contains("PROSPECCIONLLAMADA", regex=False),
        COL_CLASIFICACION
    ] = CLAS_LLAMADA


    mascara = (
        fuente.str.contains("ORIGENPERSONALIZADOCALLE", regex=False)
    )

    df.loc[
        mascara & origen.str.contains("EVENTO", regex=False, na=False),
        COL_CLASIFICACION
    ] = CLAS_EVENTO

    df.loc[
        mascara & (origen == "FANPAGE"),
        COL_CLASIFICACION
    ] = CLAS_FAN_PAGE

    df.loc[
        mascara & origen.isin(["PLAZA", "PLAZACOMERCIAL", "FASION MALL", "SENDERO","CHINAMARK"]),
        COL_CLASIFICACION
    ] = CLAS_PLAZAS

    return df




def clasificar_registros(datos: dict) -> dict:
   

    datos[TIPO_FUENTES] = _clasificar_fuentes(
        datos[TIPO_FUENTES]
    )

    return datos


# ==========================================================
# INDICADORES
# ==========================================================

IND_PISO = "Piso"

IND_LEADS_MARCA = "Leads Marca"

IND_LEADS_MKT = "Leads MKT"

IND_CALLE = "Calle"

IND_EVENTO = "Evento"

IND_FAN_PAGE = "Fan Page"

IND_PLAZAS = "Plazas"

IND_LLAMADA = "Llamada"

IND_CITAS = "Citas"

IND_DEMOS = "Demos"

# ==========================================================
# TABLA FINAL
# ==========================================================

def construir_tabla_final(datos: dict) -> dict:

    catalogo = datos["catalogo_apv"].copy()

    if catalogo.empty:

        datos["tabla_final"] = pd.DataFrame()

        return datos

    tabla = catalogo[
        [
            COL_AGENCY_ID,
            COL_AGENCIA,
            COL_GERENTE,
            COL_APV
        ]
    ].copy()

    tabla[IND_PISO] = 0

    tabla[IND_LEADS_MARCA] = 0

    tabla[IND_LEADS_MKT] = 0

    tabla[IND_CALLE] = 0

    tabla[IND_EVENTO] = 0

    tabla[IND_FAN_PAGE] = 0

    tabla[IND_PLAZAS] = 0

    tabla[IND_LLAMADA] = 0

    tabla[IND_CITAS] = 0

    tabla[IND_DEMOS] = 0

    tabla = tabla.sort_values(

        by=[

            COL_AGENCY_ID,

            COL_GERENTE,

            COL_APV

        ]

    ).reset_index(drop=True)

    datos["tabla_final"] = tabla

    return datos

# ==========================================================
# CALCULAR INDICADORES
# ==========================================================

def _contar(tabla, dataframe, columna_origen, valor, columna_destino):

    conteo = (

        dataframe[
            dataframe[columna_origen] == valor
        ]

        .groupby([COL_AGENCY_ID, COL_APV])

        .size()

        .rename(columna_destino)

        .reset_index()

    )

    tabla = tabla.drop(columns=[columna_destino], errors="ignore").merge(
        conteo,
        on=[COL_AGENCY_ID, COL_APV],
        how="left"
    )

    tabla[columna_destino] = tabla[columna_destino].fillna(0).astype(int)

    return tabla


def _contar_total(tabla, dataframe, columna_destino):

    conteo = (

        dataframe

        .groupby([COL_AGENCY_ID, COL_APV])

        .size()

        .rename(columna_destino)

        .reset_index()

    )

    tabla = tabla.drop(columns=[columna_destino], errors="ignore").merge(
        conteo,
        on=[COL_AGENCY_ID, COL_APV],
        how="left"
    )

    tabla[columna_destino] = tabla[columna_destino].fillna(0).astype(int)

    return tabla


def calcular_indicadores(datos: dict) -> dict:

    tabla = datos["tabla_final"]

    fuentes = datos[TIPO_FUENTES]

    citas = datos[TIPO_CITAS]

    demos = datos[TIPO_DEMOS]

    # ------------------------------------------
    # FUENTES
    # ------------------------------------------

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_PISO,
        IND_PISO
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_LEADS_MARCA,
        IND_LEADS_MARCA
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_LEADS_MKT,
        IND_LEADS_MKT
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_CALLE,
        IND_CALLE
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_EVENTO,
        IND_EVENTO
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_FAN_PAGE,
        IND_FAN_PAGE
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_PLAZAS,
        IND_PLAZAS
    )

    tabla = _contar(
        tabla,
        fuentes,
        COL_CLASIFICACION,
        CLAS_LLAMADA,
        IND_LLAMADA
    )

    # ------------------------------------------
    # CITAS
    # ------------------------------------------

    tabla = _contar_total(
        tabla,
        citas[
            citas[CITA_ESTATUS].str.upper().eq("ASISTIO")
        ],
        IND_CITAS
    )

    # ------------------------------------------
    # DEMOS
    # ------------------------------------------

    tabla = _contar_total(
        tabla,
        demos[
            demos[DEMO_ESTATUS].str.upper().eq("ASISTIO")
        ],
        IND_DEMOS
    )

    datos["tabla_final"] = tabla

    return datos


def homologar_apv_con_citas(datos: dict) -> dict:

    catalogo = datos["catalogo_apv"]

    if catalogo.empty:
        return datos

    equivalencias = pd.concat(
        [
            catalogo[[COL_AGENCY_ID, COL_APV]].rename(
                columns={COL_APV: "alias"}
            ).assign(apv_canonico=catalogo[COL_APV]),
            catalogo[[COL_AGENCY_ID, COL_APV, COL_APV_COMPLETO]].rename(
                columns={COL_APV_COMPLETO: "alias", COL_APV: "apv_canonico"}
            ),
            catalogo[[COL_AGENCY_ID, COL_APV, COL_APV_USUARIO]].rename(
                columns={COL_APV_USUARIO: "alias", COL_APV: "apv_canonico"}
            ),
        ],
        ignore_index=True
    )[[COL_AGENCY_ID, "alias", "apv_canonico"]]

    equivalencias["clave_apv"] = equivalencias["alias"].apply(
        _normalizar_clave_apv
    )

    equivalencias = equivalencias[equivalencias["clave_apv"] != ""]

    coincidencias = equivalencias.groupby(
        [COL_AGENCY_ID, "clave_apv"]
    )["apv_canonico"].nunique()

    claves_no_ambiguas = coincidencias[coincidencias == 1].index

    equivalencias = (
        equivalencias
        .set_index([COL_AGENCY_ID, "clave_apv"])
        .loc[claves_no_ambiguas]
        .reset_index()
        [[COL_AGENCY_ID, "clave_apv", "apv_canonico"]]
        .drop_duplicates()
    )

    equivalencias_auxiliares = catalogo[[COL_AGENCY_ID, COL_APV]].copy()
    equivalencias_auxiliares["clave_sufijo"] = equivalencias_auxiliares[
        COL_APV
    ].apply(_normalizar_clave_apv).str[1:]

    coincidencias_auxiliares = equivalencias_auxiliares.groupby(
        [COL_AGENCY_ID, "clave_sufijo"]
    )[COL_APV].nunique()

    sufijos_no_ambiguos = coincidencias_auxiliares[
        coincidencias_auxiliares == 1
    ].index

    equivalencias_auxiliares = (
        equivalencias_auxiliares
        .set_index([COL_AGENCY_ID, "clave_sufijo"])
        .loc[sufijos_no_ambiguos]
        .reset_index()
        [[COL_AGENCY_ID, "clave_sufijo", COL_APV]]
        .drop_duplicates()
        .rename(columns={COL_APV: "apv_auxiliar"})
    )

    for tipo in [TIPO_FUENTES, TIPO_DEMOS]:

        dataframe = datos[tipo]

        if dataframe.empty:
            continue

        dataframe = dataframe.copy()
        dataframe["clave_apv"] = dataframe[COL_APV].apply(
            _normalizar_clave_apv
        )

        dataframe = dataframe.merge(
            equivalencias,
            on=[COL_AGENCY_ID, "clave_apv"],
            how="left"
        )

        if tipo == TIPO_DEMOS:
            dataframe["clave_sufijo"] = dataframe["clave_apv"].str[1:]
            dataframe = dataframe.merge(
                equivalencias_auxiliares,
                on=[COL_AGENCY_ID, "clave_sufijo"],
                how="left"
            )
            dataframe["apv_canonico"] = dataframe["apv_canonico"].fillna(
                dataframe["apv_auxiliar"]
            )

        dataframe[COL_APV] = dataframe["apv_canonico"].fillna(
            dataframe[COL_APV]
        )

        columnas_auxiliares = ["clave_apv", "apv_canonico"]

        if tipo == TIPO_DEMOS:
            columnas_auxiliares.extend(["clave_sufijo", "apv_auxiliar"])

        datos[tipo] = dataframe.drop(columns=columnas_auxiliares)

    return datos


def construir_dashboard(datos: dict) -> dict:

    tabla = datos["tabla_final"]

    if tabla.empty:
        datos["dashboard"] = []
        return datos

    dashboard = []

    for (agency_id, agencia), grupo in tabla.groupby(
        [COL_AGENCY_ID, COL_AGENCIA],
        sort=True
    ):
        filas = grupo.drop(
            columns=[COL_AGENCY_ID, COL_AGENCIA]
        ).to_dict(orient="records")

        dashboard.append({
            "agency_id": int(agency_id),
            "nombre": agencia,
            "rows": filas
        })

    datos["dashboard"] = dashboard

    return datos

# ==========================================================
# FUNCIÓN PRINCIPAL
# ==========================================================

def procesar(documentos: list) -> dict:

    datos = leer_archivos(documentos)

    datos = normalizar_datos(datos)

    gerentes = {
        documento["agency_id"]: documento["gerentes"]
        for documento in documentos
    }

    datos = construir_catalogo_apv(datos, gerentes)

    datos = homologar_apv_con_citas(datos)

    datos = clasificar_registros(datos)

    datos = construir_tabla_final(datos)

    datos = calcular_indicadores(datos)

    datos = construir_dashboard(datos)

    
    return datos


# ==========================================================
# PERFORMANCE (ARCHIVO CON ENCABEZADOS DESDE B6)
# ==========================================================

def _normalizar_encabezado(valor: object) -> str:
    texto = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()
    return " ".join(texto.strip().lower().split())


def _numero(serie: pd.Series) -> pd.Series:
    return pd.to_numeric(serie, errors="coerce").fillna(0)


def _leer_performance(archivo, agencia: str) -> pd.DataFrame:
    """Lee la tabla cuyo encabezado inicia en la celda B6 (fila 6, columna B)."""
    if archivo is None:
        return pd.DataFrame()

    tabla = pd.read_excel(archivo.file, header=5)
    tabla = tabla.loc[:, ~tabla.columns.astype(str).str.startswith("Unnamed")]
    tabla.columns = [_normalizar_encabezado(columna) for columna in tabla.columns]

    if "usuario" not in tabla.columns:
        raise ValueError(f"El archivo de {agencia} no contiene la columna 'Usuario' en B6.")

    tabla = tabla.dropna(subset=["usuario"]).copy()
    tabla["usuario"] = tabla["usuario"].astype(str).str.strip()
    tabla = tabla[tabla["usuario"] != ""]
    tabla["agencia"] = agencia
    return tabla


def procesar_performance(documentos: list) -> dict:
    """Consolida los tres archivos sin usar datos del reporte de afluencia."""
    tablas = [_leer_performance(doc["archivo"], doc["agencia"]) for doc in documentos]
    tablas = [tabla for tabla in tablas if not tabla.empty]
    if not tablas:
        raise ValueError("Seleccione al menos un archivo de Performance.")

    datos = pd.concat(tablas, ignore_index=True, sort=False)
    columnas = {
        "leads": "leads", "citas asistidas": "citas_asistidas",
        "demos asistidas": "demos_asistidas", "creditos": "creditos",
        "creditos ok": "creditos_ok", "apartados": "apartados",
        "toma": "toma", "ventas mes": "ventas_mes",
        "ventas reportadas en el mes": "ventas_reportadas",
        "tiempo de respuesta": "tiempo_respuesta",
    }
    for origen, destino in columnas.items():
        datos[destino] = _numero(datos[origen]) if origen in datos.columns else 0

    # Da prioridad a los resultados del embudo: demo, crédito aprobado y venta.
    datos["puntaje"] = (
        datos["citas_asistidas"] * 2 + datos["demos_asistidas"] * 4 +
        datos["creditos_ok"] * 5 + datos["apartados"] * 6 +
        datos["toma"] * 6 + datos["ventas_mes"] * 10 +
        datos["ventas_reportadas"] * 10
    ).round(1)

    def clasificar(grupo: pd.DataFrame, agencia: str) -> pd.DataFrame:
        grupo = grupo.copy()
        grupo["agencia"] = agencia
        activos = grupo.loc[grupo["puntaje"] > 0, "puntaje"]
        if activos.empty:
            grupo["nivel"] = "En riesgo"
            return grupo
        bajo, alto = activos.quantile([0.33, 0.66]).tolist()
        grupo["nivel"] = "En seguimiento"
        grupo.loc[grupo["puntaje"] <= bajo, "nivel"] = "En riesgo"
        grupo.loc[grupo["puntaje"] >= alto, "nivel"] = "Buen performance"
        grupo.loc[grupo["puntaje"] == 0, "nivel"] = "En riesgo"
        return grupo

    datos = pd.concat(
        [clasificar(grupo, agencia) for agencia, grupo in datos.groupby("agencia")],
        ignore_index=True,
    )
    salida = datos[["agencia", "usuario", "leads", "citas_asistidas", "demos_asistidas",
                    "creditos", "creditos_ok", "apartados", "toma", "ventas_mes",
                    "ventas_reportadas", "tiempo_respuesta", "puntaje", "nivel"]]
    salida = salida.sort_values(["agencia", "puntaje", "usuario"], ascending=[True, False, True])
    resumen = salida["nivel"].value_counts().to_dict()
    return {"rows": salida.to_dict(orient="records"), "summary": resumen}
