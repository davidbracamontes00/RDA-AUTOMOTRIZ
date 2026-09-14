/* ========================================================= */
/* STATE.JS                                                  */
/* Configuración y estado global de la aplicación            */
/* ========================================================= */


/*======================================================*/
/* NIVELES DE LOG                                       */
/*======================================================*/

const LOG_LEVELS = Object.freeze({

    DEBUG: 10,

    INFO: 20,

    SUCCESS: 25,

    WARN: 30,

    ERROR: 40,

    NONE: 99

});


/*======================================================*/
/* CONFIGURACIÓN GENERAL                                */
/*======================================================*/

const CONFIG = Object.freeze({

    APP_NAME: "Reporte de Afluencia MG",

    APP_VERSION: "1.0.0",

    API_BASE_URL: window.location.origin,

    REQUEST_TIMEOUT: 60000,

    DEFAULT_PROGRESS: 0,

    LOG_LEVEL: LOG_LEVELS.DEBUG

});


/*======================================================*/
/* ENDPOINTS DEL BACKEND                                */
/*======================================================*/

const API_ENDPOINTS = Object.freeze({

    PROCESS: "/process",

    DOWNLOAD: "/download",

    HEALTH: "/health"

});


/*======================================================*/
/* ESTADOS DE LA APLICACIÓN                             */
/*======================================================*/

const APP_STATUS = Object.freeze({

    IDLE: "idle",

    READY: "ready",

    VALIDATING: "validating",

    PROCESSING: "processing",

    SUCCESS: "success",

    ERROR: "error"

});


/*======================================================*/
/* TIPOS DE ARCHIVOS                                    */
/*======================================================*/

const FILE_TYPES = Object.freeze({

    FUENTES: "fuentes",

    CITAS: "citas",

    DEMOS: "demos"

});


/*======================================================*/
/* IDENTIFICADORES DE AGENCIAS                          */
/*======================================================*/

const AGENCY_IDS = Object.freeze({

    CHIHUAHUA: 1,

    JUAREZ: 2,

    DELICIAS: 3

});


/*======================================================*/
/* EXTENSIONES PERMITIDAS                               */
/*======================================================*/

const ALLOWED_EXTENSIONS = Object.freeze([

    "xlsx",

    "xls"

]);


/*======================================================*/
/* CLASES CSS                                           */
/*======================================================*/

const CSS_CLASSES = Object.freeze({

    FILE_STATUS: {

        WAITING: "estado-espera",

        SELECTED: "estado-seleccionado",

        VALIDATING: "estado-validando",

        SUCCESS: "estado-correcto",

        ERROR: "estado-error"

    },

    PROCESS_STATUS: {

        WAITING: "estado-espera",

        PROCESSING: "estado-procesando",

        SUCCESS: "estado-correcto",

        ERROR: "estado-error"

    },

    BUTTON_STATUS: {

        WAITING: "boton-espera",

        READY: "boton-listo",

        PROCESSING: "boton-procesando",

        FINISHED: "boton-finalizado",

        ERROR: "boton-error"

    },

    PANEL: {

        OPEN: "abierto"

    }

});


/*======================================================*/
/* CLASES DEL REPORTE                                   */
/*======================================================*/

const REPORT_CLASSES = Object.freeze({

    AGENCY: "agency-report",

    MANAGER: "manager-row",

    SELLER: "seller-row",

    TABLE: "report-table",

    HEADER: "report-header",

    BODY: "report-body"

});


/*======================================================*/
/* EVENTOS                                              */
/*======================================================*/

const EVENTS = Object.freeze({

    CLICK: "click",

    CHANGE: "change",

    INPUT: "input",

    SUBMIT: "submit"

});


/*======================================================*/
/* ACCIONES DE LA APLICACIÓN                            */
/*======================================================*/

const ACTIONS = Object.freeze({

    PROCESS: "PROCESS",

    DOWNLOAD: "DOWNLOAD",

    RESET: "RESET",

    SELECT_FILE: "SELECT_FILE",

    MANAGER_CHANGED: "MANAGER_CHANGED",

    BEFORE_UNLOAD: "BEFORE_UNLOAD"

});


/*======================================================*/
/* MENSAJES DEL SISTEMA                                 */
/*======================================================*/

const MESSAGES = Object.freeze({

    READY: "Listo para comenzar.",

    SELECT_FILES: "Selecciona los archivos necesarios.",

    VALIDATING: "Validando información...",

    PROCESSING: "Procesando información...",

    SUCCESS: "Proceso finalizado correctamente.",

    ERROR: "Ocurrió un error durante el proceso."

});


/*======================================================*/
/* LÍMITES DE LA APLICACIÓN                             */
/*======================================================*/

const LIMITS = Object.freeze({

    MAX_AGENCIES: 3,

    FILES_PER_AGENCY: 3,

    MAX_PROGRESS: 100,

    MIN_PROGRESS: 0

});


/* ========================================================= */
/* ESTADO GLOBAL                                            */
/* ========================================================= */

function createFileState() {

    return {

        file: null,

        name: "",

        extension: "",

        size: 0,

        lastModified: null,

        loaded: false,

        valid: false

    };

}


function createAgencyState(id) {

    return {

        id,

        nombre: "",

        gerentes: []

    };

}


function createAgenciesState() {

    const agencies = {};
    Object.values(AGENCY_IDS).forEach(id => {

        agencies[id] = createAgencyState(id);
    });
    return agencies;
}

function createAgencyFiles() {
    return {
        fuentes: createFileState(),
        citas: createFileState(),
        demos: createFileState()
    };
}



function createFilesState() {

    const files = {};

    Object.values(AGENCY_IDS).forEach(id => {

        files[id] = createAgencyFiles();

    });

    return files;
}

/*======================================================*/
/* ESTADO CENTRAL DE LA APLICACIÓN                      */
/*======================================================*/

const AppState = {

    /*--------------------------------------------------*/
    /* Aplicación                                       */
    /*--------------------------------------------------*/

    app: {

        status: APP_STATUS.IDLE,

        initialized: false,

        processing: false,

        dirty: false,

        progress: CONFIG.DEFAULT_PROGRESS,

        message: MESSAGES.READY

    },


    /*--------------------------------------------------*/
    /* Sesión de Trabajo                                */
    /*--------------------------------------------------*/

    session: {

        id: crypto.randomUUID(),

        startedAt: null,

        finishedAt: null

    },

    /*--------------------------------------------------*/
    /* Agencias                                         */
    /*--------------------------------------------------*/
    agencies: createAgenciesState(),

    /*--------------------------------------------------*/
    /* Archivos                                         */
    /*--------------------------------------------------*/

    files: createFilesState(),

    /*--------------------------------------------------*/
    /* Comunicación con Backend                         */
    /*--------------------------------------------------*/

    api: {

        connected: false,

        requestInProgress: false,

        lastRequest: null,

        lastResponse: null,

        lastStatusCode: null

    },


    /*--------------------------------------------------*/
    /* Resultado                                        */
    /*--------------------------------------------------*/

    result: {

        data: null,

        excelReady: false,

        downloadUrl: null,

        fileName: null,

        generatedAt: null

    },


    /*--------------------------------------------------*/
    /* Errores                                          */
    /*--------------------------------------------------*/

    error: {

        hasError: false,

        code: null,

        message: null,

        detail: null

    },


    /*--------------------------------------------------*/
    /* Métricas                                         */
    /*--------------------------------------------------*/

    metrics: {

        processTime: 0,

        filesLoaded: 0,

        panelsBuilt: 0,

        tablesBuilt: 0

    }

};

/* ========================================================= */
/* ADMINISTRADOR DEL ESTADO                                 */
/* ========================================================= */

const State = Object.freeze({

    /*--------------------------------------------------*/
    /* Aplicación                                       */
    /*--------------------------------------------------*/

    setStatus(status) {

        AppState.app.status = status;

    },


    setMessage(message) {

        AppState.app.message = message;

    },


    setProgress(value) {

        AppState.app.progress = Math.max(

            LIMITS.MIN_PROGRESS,

            Math.min(LIMITS.MAX_PROGRESS, value)

        );

    },


    markDirty(value = true) {

        AppState.app.dirty = value;

    },


    startProcess() {

        AppState.app.processing = true;

        AppState.session.startedAt = new Date();

        AppState.session.finishedAt = null;

    },


    finishProcess() {

        AppState.app.processing = false;

        AppState.session.finishedAt = new Date();

        if (AppState.session.startedAt) {

            AppState.metrics.processTime =

                AppState.session.finishedAt -

                AppState.session.startedAt;

        }

    },


    /*--------------------------------------------------*/
    /* Archivos                                         */
    /*--------------------------------------------------*/

    setFile(agencyId, fileType, file) {

        const target = AppState.files[agencyId][fileType];

        if (!target) return;

        target.file = file;
        target.name = file.name;
        target.size = file.size;
        target.extension = file.name.split(".").pop().toLowerCase();
        target.lastModified = new Date(file.lastModified);
        target.loaded = true;
        target.valid = true;

        this.updateLoadedFiles();

        this.markDirty();

    },


    clearFile(agencyId, fileType) {

        const target = AppState.files[agencyId]?.[fileType];

        if (!target) return;

        Object.assign(

            target,

            createFileState()
        );
        this.updateLoadedFiles();
    },


    setFileValidation(agencyId, fileType, valid) {

        const target = AppState.files[agencyId]?.[fileType];

        if (!target) return;

        target.valid = valid;

    },


    updateLoadedFiles() {

        let total = 0;

        Object.values(AppState.files).forEach(

            agency => {

                Object.values(agency).forEach(

                    file => {

                        if (file.loaded) {

                            total++;

                        }

                    }

                );

            }

        );

        AppState.metrics.filesLoaded = total;

    },


    /*--------------------------------------------------*/
    /* Agencias                                         */
    /*--------------------------------------------------*/

    setManagers(agencyId, managers) {

        if (!AppState.agencies[agencyId]) return;

        AppState.agencies[agencyId].gerentes = [

            ...managers

        ];

        this.markDirty();

    },


    /*--------------------------------------------------*/
    /* Backend                                          */
    /*--------------------------------------------------*/

    setApiConnected(value) {

        AppState.api.connected = value;

    },


    setRequest(request) {

        AppState.api.requestInProgress = true;

        AppState.api.lastRequest = request;

    },


    finishRequest(response, statusCode) {

        AppState.api.requestInProgress = false;

        AppState.api.lastResponse = response;

        AppState.api.lastStatusCode = statusCode;

    },


    /*--------------------------------------------------*/
    /* Resultado                                        */
    /*--------------------------------------------------*/

    setResult(data) {

        AppState.result.data = data;

    },


    setExcel(url, filename) {

        AppState.result.downloadUrl = url;

        AppState.result.fileName = filename;

        AppState.result.generatedAt = new Date();

        AppState.result.excelReady = true;

    },


    /*--------------------------------------------------*/
    /* Errores                                          */
    /*--------------------------------------------------*/

    setError(error) {

        AppState.error.hasError = true;

        AppState.error.code = error.code ?? null;

        AppState.error.message =

            error.message ??

            "Error desconocido";

        AppState.error.detail =

            error.detail ?? null;

    },


    clearError() {

        AppState.error.hasError = false;

        AppState.error.code = null;

        AppState.error.message = null;

        AppState.error.detail = null;

    },


    /*--------------------------------------------------*/
    /* Consultas                                        */
    /*--------------------------------------------------*/

   allFilesLoaded() {

        return Object.values(AppState.files).some(

            agency =>

                agency.fuentes.loaded &&
                agency.citas.loaded &&
                agency.demos.loaded

        );

    },

    allFilesValid() {

        return Object.values(AppState.files).some(

            agency =>

                agency.fuentes.loaded &&
                agency.citas.loaded &&
                agency.demos.loaded &&

                agency.fuentes.valid &&
                agency.citas.valid &&
                agency.demos.valid

        );

    },


    /*--------------------------------------------------*/
    /* Reinicio Completo                                */
    /*--------------------------------------------------*/

    reset() {

        AppState.app.status = APP_STATUS.IDLE;

        AppState.app.processing = false;

        AppState.app.dirty = false;

        AppState.app.progress = CONFIG.DEFAULT_PROGRESS;

        AppState.app.message = MESSAGES.READY;

        AppState.session.id = crypto.randomUUID();

        AppState.session.startedAt = null;

        AppState.session.finishedAt = null;

        AppState.result.data = null;

        AppState.result.excelReady = false;

        AppState.result.downloadUrl = null;

        AppState.result.fileName = null;

        AppState.result.generatedAt = null;

        AppState.api.connected = false;

        AppState.api.requestInProgress = false;

        AppState.api.lastRequest = null;

        AppState.api.lastResponse = null;

        AppState.api.lastStatusCode = null;

        AppState.metrics.processTime = 0;

        AppState.metrics.filesLoaded = 0;

        AppState.metrics.panelsBuilt = 0;

        AppState.metrics.tablesBuilt = 0;

        Object.values(AppState.files).forEach(

            agency => {

                Object.keys(agency).forEach(

                    fileType => {

                        agency[fileType] =

                            createFileState();

                    }

                );

            }

        );

    }

});


