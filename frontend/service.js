/* ========================================================= */
/* SERVICES.JS                                               */
/* Servicios y lógica de negocio                             */
/* ========================================================= */


/* ========================================================= */
/* VALIDATOR                                                 */
/* ========================================================= */

const Validator = (() => {

    /*==================================================*/
    /* RESPUESTA ESTÁNDAR                               */
    /*==================================================*/

    function success() {

        return {

            valid: true,

            code: null,

            message: null

        };

    }


    function fail(code, message) {

        return {

            valid: false,

            code,

            message

        };

    }


    /*==================================================*/
    /* PROCESAR                                         */
    /*==================================================*/

    function canProcess() {

        if (AppState.app.processing) {

            return fail(

                "PROCESS_RUNNING",

                "Ya existe un proceso en ejecución."

            );

        }

        if (!State.allFilesLoaded()) {

            return fail(

                "FILES_MISSING",

                "Debe seleccionar todos los archivos."

            );

        }

        if (!State.allFilesValid()) {

            return fail(

                "FILES_INVALID",

                "Existen archivos que aún no son válidos."

            );

        }

        return success();

    }


    /*==================================================*/
    /* DESCARGAR                                        */
    /*==================================================*/

    function canDownload() {

        if (!AppState.result.excelReady) {

            return fail(

                "EXCEL_NOT_READY",

                "Todavía no existe un archivo Excel disponible."

            );

        }

        return success();

    }


    /*==================================================*/
    /* REINICIAR                                        */
    /*==================================================*/

    function canReset() {

        if (AppState.app.processing) {

            return fail(

                "PROCESS_RUNNING",

                "No puede reiniciar durante un procesamiento."

            );

        }

        return success();

    }


    /*==================================================*/
    /* SELECCIONAR ARCHIVOS                             */
    /*==================================================*/

    function canSelectFile() {

        if (AppState.app.processing) {

            return fail(

                "PROCESS_RUNNING",

                "No es posible cambiar archivos mientras se procesa."

            );

        }

        return success();

    }


    /*==================================================*/
    /* BACKEND                                          */
    /*==================================================*/

    function hasBackend() {

        if (!AppState.api.connected) {

            return fail(

                "BACKEND_OFFLINE",

                "No hay conexión con el servidor."

            );

        }

        return success();

    }


    /*==================================================*/
    /* RESPUESTA DEL BACKEND                            */
    /*==================================================*/

    function hasResponse(data) {

        if (!data) {

            return fail(

                "EMPTY_RESPONSE",

                "El servidor no devolvió información."

            );

        }

        return success();

    }


    /*==================================================*/
    /* DASHBOARD                                        */
    /*==================================================*/

    function hasDashboard() {

        if (!DOM.app.dashboard) {

            return fail(

                "DASHBOARD_NOT_FOUND",

                "No existe el contenedor del dashboard."

            );

        }

        return success();

    }


    /*==================================================*/
    /* ARCHIVO                                          */
    /*==================================================*/

    function isValidFile(file) {

        if (!file) {

            return fail(

                "FILE_EMPTY",

                "No se seleccionó ningún archivo."

            );

        }

        const extension =

            file.name
                .split(".")
                .pop()
                .toLowerCase();

        if (

            !ALLOWED_EXTENSIONS.includes(extension)

        ) {

            return fail(

                "INVALID_EXTENSION",

                "El archivo seleccionado no es válido."

            );

        }

        return success();

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        canProcess,

        canDownload,

        canReset,

        canSelectFile,

        hasBackend,

        hasResponse,

        hasDashboard,

        isValidFile

    });

})();



/* ========================================================= */
/* LOGGER                                                    */
/* ========================================================= */

const Logger = (() => {

    /*==================================================*/
    /* CONFIGURACIÓN                                    */
    /*==================================================*/

    const MAX_HISTORY = 500;

    const CURRENT_LEVEL = CONFIG.LOG_LEVEL;

    const history = [];

    let nextId = 1;


    /*==================================================*/
    /* FECHA Y HORA                                     */
    /*==================================================*/

    function timestamp() {

        return new Date().toLocaleString(

            "es-MX",

            {

                hour12: false

            }

        );

    }


    /*==================================================*/
    /* ESCRITURA INTERNA                                */
    /*==================================================*/

    function write(

        level,

        levelName,

        message,

        data = null

    ) {

        if (level < CURRENT_LEVEL) {

            return;

        }

        const entry = {

            id: nextId++,

            timestamp: timestamp(),

            level: levelName,

            message,

            data

        };

        history.push(entry);

        if (history.length > MAX_HISTORY) {

            history.shift();

        }

        const prefix =

            `[${entry.timestamp}] [${entry.level}]`;

        switch (levelName) {

            case "ERROR":

                console.error(
                    prefix,
                    message,
                    data ?? ""
                );

                break;

            case "WARN":

                console.warn(
                    prefix,
                    message,
                    data ?? ""
                );

                break;

            case "SUCCESS":

                console.info(
                    prefix,
                    `✅ ${message}`,
                    data ?? ""
                );

                break;

            case "DEBUG":

                console.debug(
                    prefix,
                    message,
                    data ?? ""
                );

                break;

            default:

                console.info(
                    prefix,
                    message,
                    data ?? ""
                );

        }

    }


    /*==================================================*/
    /* NIVELES                                          */
    /*==================================================*/

    function debug(message, data = null) {

        write(

            LOG_LEVELS.DEBUG,

            "DEBUG",

            message,

            data

        );

    }


    function info(message, data = null) {

        write(

            LOG_LEVELS.INFO,

            "INFO",

            message,

            data

        );

    }


    function success(message, data = null) {

        write(

            LOG_LEVELS.SUCCESS,

            "SUCCESS",

            message,

            data

        );

    }


    function warn(message, data = null) {

        write(

            LOG_LEVELS.WARN,

            "WARN",

            message,

            data

        );

    }


    function error(message, data = null) {

        write(

            LOG_LEVELS.ERROR,

            "ERROR",

            message,

            data

        );

    }


    /*==================================================*/
    /* CONSULTAS                                        */
    /*==================================================*/

    function getHistory() {

        return [...history];

    }


    function clear() {

        history.length = 0;

        nextId = 1;

    }


    function count() {

        return history.length;

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        debug,

        info,

        success,

        warn,

        error,

        getHistory,

        clear,

        count

    });

})();


/* ========================================================= */
/* FILE HANDLER                                              */
/* ========================================================= */

const FileHandler = (() => {

    /*==================================================*/
    /* APERTURA DE ARCHIVO                              */
    /*==================================================*/

    async function open(agencyId, fileType) {

        const validation = Validator.canSelectFile();

        if (!validation.valid) {

            Logger.warn(validation.message);

            return;

        }

        try {

            const file = await requestFile();

            if (!file) {

                Logger.info(
                    "Selección de archivo cancelada."
                );

                return;

            }

            select(

                agencyId,

                fileType,

                file

            );

        }

        catch (error) {

            Logger.error(

                "Error al seleccionar el archivo.",

                error

            );

        }

    }


    /*==================================================*/
    /* SELECCIÓN                                        */
    /*==================================================*/

    function select(

        agencyId,

        fileType,

        file

    ) {

        const validation =

            Validator.isValidFile(file);

        if (!validation.valid) {

            Logger.warn(validation.message);

            return;

        }

        State.setFile(

            agencyId,

            fileType,

            file

        );

        UI.Agencies.updateFile(

            agencyId,

            fileType,

            file.name

        );

        UI.Buttons.refresh();

        Logger.success(

            `${file.name} seleccionado.`

        );

    }


    /*==================================================*/
    /* INPUT TEMPORAL                                   */
    /*==================================================*/

    function requestFile() {

        return new Promise(resolve => {

            const input =

                document.createElement("input");

            input.type = "file";

            input.accept =

                ALLOWED_EXTENSIONS

                    .map(ext => `.${ext}`)

                    .join(",");

            input.style.display = "none";

            document.body.appendChild(input);

            input.addEventListener(

                "change",

                event => {

                    const file =

                        event.target.files[0] ?? null;

                    document.body.removeChild(input);

                    resolve(file);

                },

                {

                    once: true

                }

            );

            input.click();

        });

    }


    /*==================================================*/
    /* EJECUCIÓN DESDE DISPATCHER                        */
    /*==================================================*/

    async function execute(payload) {

        const {

            agencyId,

            fileType

        } = payload;

        await open(

            agencyId,

            fileType

        );

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        execute,

        open

    });

})();



/* ========================================================= */
/* API CLIENT                                                */
/* ========================================================= */

const ApiClient = (() => {

    /*==================================================*/
    /* PETICIÓN POST                                    */
    /*==================================================*/

    async function post(endpoint, body) {

        const response = await fetch(

            `${CONFIG.API_BASE_URL}${endpoint}`,

            {

                method: "POST",

                body

            }

        );

        if (!response.ok) {

            let message = `Error HTTP ${response.status}`;

            try {

                const payload = await response.json();
                message = payload.detail || payload.message || message;

            } catch (_) {

                // Conserva el mensaje HTTP genérico cuando la respuesta no es JSON.

            }

            throw new Error(

                message

            );

        }

        return await response.json();

    }


    /*==================================================*/
    /* PETICIÓN GET                                     */
    /*==================================================*/

    async function get(endpoint) {

        const response = await fetch(

            `${CONFIG.API_BASE_URL}${endpoint}`

        );

        if (!response.ok) {

            throw new Error(

                `Error HTTP ${response.status}`

            );

        }

        return await response.json();

    }


    /*==================================================*/
    /* PROCESAR INFORMACIÓN                             */
    /*==================================================*/

    async function process(formData) {

        return await post(

            API_ENDPOINTS.PROCESS,

            formData

        );

    }


    /*==================================================*/
    /* DESCARGAR EXCEL                                  */
    /*==================================================*/

    async function download() {

        return await get(

            API_ENDPOINTS.DOWNLOAD

        );

    }


    /*==================================================*/
    /* HEALTH CHECK                                     */
    /*==================================================*/

    async function health() {

        return await get(

            API_ENDPOINTS.HEALTH

        );

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        process,

        download,

        health

    });

})();


/* ========================================================= */
/* PROCESS HANDLER                                           */
/* ========================================================= */

const ProcessHandler = (() => {

    /*==================================================*/
    /* EJECUCIÓN PRINCIPAL                              */
    /*==================================================*/

    async function execute() {

        const validation = Validator.canProcess();

        if (!validation.valid) {

            Logger.warn(validation.message);

            return;

        }

        try {

            State.startProcess();

            UI.Buttons.processingProcess();

            ProgressManager.reset();

            const formData = buildFormData();

            ProgressManager.update({

                percentage: 20,

                action: "Enviando información al servidor..."

            });

            const result = await ApiClient.process(formData);

            ProgressManager.update({

                percentage: 80,

                action: "Construyendo reporte..."

            });

            State.setResult(result);

            if (result.excel_ready) {

                State.setExcel(
                    result.download_url,
                    result.download_url.split("/").pop()
                );

            }

            DashboardRenderer.render(result.dashboard);

            State.finishProcess();

            ProgressManager.complete();

            UI.Buttons.finishProcess();

            UI.Buttons.refresh();

            Logger.success(

                "Proceso finalizado correctamente."

            );

        }

        catch (error) {

            State.finishProcess();

            State.setError(error);

            UI.Buttons.errorProcess();

            Logger.error(

                "Error durante el procesamiento.",

                error

            );

        }

    }


    /*==================================================*/
    /* CREAR FORMDATA                                   */
    /*==================================================*/

    function buildFormData() {

        const formData = new FormData();


        Object.entries(AppState.files).forEach(

            ([agencyId, files]) => {

                Object.entries(files).forEach(

                    ([fileType, file]) => {

                        if (!file.loaded) return;

                        formData.append(

                            `${fileType}_${agencyId}`,

                            file.file,

                            file.name

                        );

                    }

                );

            }

        );


        Object.values(AppState.agencies).forEach(

            agency => {

                formData.append(

                    `agencia_${agency.id}`,

                    agency.nombre

                );

                agency.gerentes.forEach(

                    (manager, index) => {

                        formData.append(

                            `gerente_${agency.id}_${index + 1}`,

                            manager

                        );

                    }

                );

            }

        );


        return formData;

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        execute

    });

})();
