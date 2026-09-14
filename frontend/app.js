/* ========================================================= */
/* APP.JS                                                    */
/* Punto de entrada de la aplicación                         */
/* ========================================================= */


/*======================================================*/
/* PUNTO DE ENTRADA                                     */
/*======================================================*/

document.addEventListener(
    "DOMContentLoaded",
    bootstrap
);


/*======================================================*/
/* REGISTRO DE HANDLERS                                 */
/*======================================================*/

function registerHandlers() {

    Dispatcher.register(
        ACTIONS.SELECT_FILE,
        FileHandler
    );

    Dispatcher.register(
        ACTIONS.PROCESS,
        ProcessHandler
    );

}


/*======================================================*/
/* ARRANQUE DE LA APLICACIÓN                            */
/*======================================================*/

async function bootstrap() {

    console.group(
        `${CONFIG.APP_NAME} v${CONFIG.APP_VERSION}`
    );

    try {

        initializeApplication();

        Logger.success(
            "Aplicación iniciada correctamente."
        );

    }

    catch (error) {

        handleInitializationError(error);

    }

    finally {

        console.groupEnd();

    }

}


/*======================================================*/
/* INICIALIZACIÓN GENERAL                               */
/*======================================================*/

function initializeApplication() {

    validateDOM();

    initializeState();

    initializeButtons();

    initializeProgress();

    initializeDashboard();

    initializeEvents();

    initializeInterface();

    registerHandlers();

}


/*======================================================*/
/* ESTADO INICIAL                                       */
/*======================================================*/

function initializeState() {

    State.reset();

    AppState.app.initialized = true;

}


/*======================================================*/
/* BOTONES                                              */
/*======================================================*/

function initializeButtons() {

    DOM.actions.process.disabled = true;

    DOM.actions.download.disabled = true;

    DOM.actions.reset.disabled = false;

}


/*======================================================*/
/* PANEL DE PROGRESO                                    */
/*======================================================*/

function initializeProgress() {

    ProgressManager.reset();

}


/*======================================================*/
/* DASHBOARD                                            */
/*======================================================*/

function initializeDashboard() {

    DOM.app.dashboard.innerHTML = "";

}


/*======================================================*/
/* INTERFAZ                                             */
/*======================================================*/

function initializeInterface() {

    Object.values(DOM.agencies).forEach(agency => {

        agency.status.className =
            "estado estado-espera";

        agency.status.textContent =
            "Esperando archivos";

    });

}


/*======================================================*/
/* EVENTOS                                              */
/*======================================================*/

function initializeEvents() {

    Object.entries(DOM.agencies).forEach(([id, agency]) => {

        agency.files.fuentes.button.addEventListener(
            "click",
            () => Dispatcher.dispatch(
                ACTIONS.SELECT_FILE,
                {
                    agencyId: Number(id),
                    fileType: FILE_TYPES.FUENTES
                }
            )
        );

        agency.files.citas.button.addEventListener(
            "click",
            () => Dispatcher.dispatch(
                ACTIONS.SELECT_FILE,
                {
                    agencyId: Number(id),
                    fileType: FILE_TYPES.CITAS
                }
            )
        );

        agency.files.demos.button.addEventListener(
            "click",
            () => Dispatcher.dispatch(
                ACTIONS.SELECT_FILE,
                {
                    agencyId: Number(id),
                    fileType: FILE_TYPES.DEMOS
                }
            )
        );

    });


    DOM.actions.process.addEventListener(
        "click",
        () => Dispatcher.dispatch(
            ACTIONS.PROCESS
        )
    );


    DOM.actions.download.addEventListener(
        "click",
        () => {

            if (!AppState.result.excelReady) {

                return;

            }

            window.location.assign(AppState.result.downloadUrl);

        }
    );


    DOM.actions.reset.addEventListener(
        "click",
        () => location.reload()
    );

    DOM.actions.report.addEventListener("click", Views.mostrarReporte);
    DOM.actions.performance.addEventListener("click", Views.mostrarPerformance);

}


/*======================================================*/
/* MANEJO DE ERRORES                                    */
/*======================================================*/

function handleInitializationError(error) {

    console.error(error);

    State.setStatus(
        APP_STATUS.ERROR
    );

    State.setError(error);

    alert(

        "La aplicación no pudo inicializarse correctamente.\n\n" +
        "Revise la consola para obtener más información."

    );

}
