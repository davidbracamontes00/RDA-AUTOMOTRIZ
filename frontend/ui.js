/* ========================================================= */
/* UI.JS                                                     */
/* ========================================================= */

function createDOMAgencies() {

    const agencies = {};

    Object.values(AGENCY_IDS).forEach(id => {

        agencies[id] = createAgencyDOM(id);

    });

    return agencies;

}

const DOM = Object.freeze({

    /*--------------------------------------------------*/
    /* Aplicación                                       */
    /*--------------------------------------------------*/

    app: {

        dashboard: document.getElementById("dashboard"),

        reporte: document.getElementById("vistaReporte"),

        performance: document.getElementById("vistaPerformance")

    },


    /*--------------------------------------------------*/
    /* Botones                                          */
    /*--------------------------------------------------*/

    actions: {

        process: document.getElementById("btn_procesar"),

        download: document.getElementById("btn_descargar"),

        reset: document.getElementById("btn_reiniciar"),

        report: document.getElementById("btnReporte"),

        performance: document.getElementById("btnPerformance")

    },


    /*--------------------------------------------------*/
    /* Panel de progreso                                */
    /*--------------------------------------------------*/

    progress: {

        percentage: document.getElementById("porcentaje_progreso"),

        car: document.getElementById("carrito"),

        currentAgency: document.getElementById("agencia_actual"),

        currentAction: document.getElementById("accion_actual"),

        counter: document.getElementById("contador_archivos")

    },


    /*--------------------------------------------------*/
    /* Agencias                                         */
    /*--------------------------------------------------*/

    agencies: createDOMAgencies()

});


/*======================================================*/
/* FÁBRICA DE REFERENCIAS DE AGENCIA                    */
/*======================================================*/

function createAgencyDOM(id) {

    return {

        card: document.getElementById(`agencia_${id}`),

        name: document.getElementById(`nombre_agencia_${id}`),

        status: document.getElementById(`estado_${id}`),

        managers: [

            document.getElementById(`gerente_${id}_1`),

            document.getElementById(`gerente_${id}_2`)

        ].filter(Boolean),

        files: {

            fuentes: {

                button: document.getElementById(`btn_fuentes_${id}`),

                status: document.getElementById(`ok_fuentes_${id}`)

            },

            citas: {

                button: document.getElementById(`btn_citas_${id}`),

                status: document.getElementById(`ok_citas_${id}`)

            },

            demos: {

                button: document.getElementById(`btn_demos_${id}`),

                status: document.getElementById(`ok_demos_${id}`)

            }

        }

    };

}


/*======================================================*/
/* DIAGNÓSTICO DEL DOM                                  */
/*======================================================*/

function validateDOM() {

    const errors = [];

    const required = [

        {
            name: "Dashboard",
            element: DOM.app.dashboard
        },

        {
            name: "Botón Procesar",
            element: DOM.actions.process
        },

        {
            name: "Botón Descargar",
            element: DOM.actions.download
        },

        {
            name: "Botón Reiniciar",
            element: DOM.actions.reset
        },

        {
            name: "Porcentaje",
            element: DOM.progress.percentage
        },

        {
            name: "Carrito",
            element: DOM.progress.car
        },

        {
            name: "Agencia Actual",
            element: DOM.progress.currentAgency
        },

        {
            name: "Acción Actual",
            element: DOM.progress.currentAction
        },

        {
            name: "Contador",
            element: DOM.progress.counter
        }

    ];


    required.forEach(item => {

        if (!item.element) {

            errors.push(item.name);

        }

    });


    Object.entries(DOM.agencies).forEach(

        ([id, agency]) => {

            if (!agency.card) {

                errors.push(`Agencia ${id}`);

            }

            if (!agency.name) {

                errors.push(`Nombre Agencia ${id}`);

            }

            if (!agency.status) {

                errors.push(`Estado Agencia ${id}`);

            }

        }

    );


    if (errors.length > 0) {

        console.error("========================================");
        console.error("ERROR AL INICIALIZAR LA INTERFAZ");
        console.error("========================================");

        errors.forEach(

            error => console.error("•", error)

        );

        throw new Error(

            "La interfaz no pudo inicializarse correctamente."

        );

    }


    console.info("========================================");
    console.info(CONFIG.APP_NAME);
    console.info(`Versión: ${CONFIG.APP_VERSION}`);
    console.info(`Agencias detectadas: ${Object.keys(DOM.agencies).length}`);
    console.info("DOM inicializado correctamente.");
    console.info("========================================");

}


/* ========================================================= */
/* UI MANAGER                                                */
/* ========================================================= */

const UI = Object.freeze({

    /*======================================================*/
    /* BOTONES                                              */
    /*======================================================*/

    Buttons: {

        /*----------------------------------------------*/
        /* Procesar                                     */
        /*----------------------------------------------*/

        enableProcess() {

            DOM.actions.process.disabled = false;

            this.setProcessState(
                CSS_CLASSES.BUTTON_STATUS.READY
            );

        },


        disableProcess() {

            DOM.actions.process.disabled = true;

            this.setProcessState(
                CSS_CLASSES.BUTTON_STATUS.WAITING
            );

        },


        processingProcess() {

            DOM.actions.process.disabled = true;

            this.setProcessState(
                CSS_CLASSES.BUTTON_STATUS.PROCESSING
            );

        },


        finishProcess() {

            DOM.actions.process.disabled = true;

            this.setProcessState(
                CSS_CLASSES.BUTTON_STATUS.FINISHED
            );

        },


        errorProcess() {

            DOM.actions.process.disabled = false;

            this.setProcessState(
                CSS_CLASSES.BUTTON_STATUS.ERROR
            );

        },


        /*----------------------------------------------*/
        /* Descargar                                    */
        /*----------------------------------------------*/

        enableDownload() {

            DOM.actions.download.disabled = false;

        },


        disableDownload() {

            DOM.actions.download.disabled = true;

        },


        /*----------------------------------------------*/
        /* Reiniciar                                    */
        /*----------------------------------------------*/

        enableReset() {

            DOM.actions.reset.disabled = false;

        },


        disableReset() {

            DOM.actions.reset.disabled = true;

        },


        /*----------------------------------------------*/
        /* Actualizar Estado de Botones                 */
        /*----------------------------------------------*/

        refresh() {

            if (

                State.allFilesLoaded() &&

                !AppState.app.processing

            ) {

                this.enableProcess();

            }

            else {

                this.disableProcess();

            }


            if (AppState.result.excelReady) {

                this.enableDownload();

            }

            else {

                this.disableDownload();

            }


            this.enableReset();

        },


        /*----------------------------------------------*/
        /* Estado Visual del Botón Procesar             */
        /*----------------------------------------------*/

        setProcessState(stateClass) {

            DOM.actions.process.classList.remove(

                CSS_CLASSES.BUTTON_STATUS.WAITING,

                CSS_CLASSES.BUTTON_STATUS.READY,

                CSS_CLASSES.BUTTON_STATUS.PROCESSING,

                CSS_CLASSES.BUTTON_STATUS.FINISHED,

                CSS_CLASSES.BUTTON_STATUS.ERROR

            );

            DOM.actions.process.classList.add(

                stateClass

            );

        }

    },


    /*======================================================*/
    /* AGENCIAS                                             */
    /*======================================================*/

    Agencies: {

        /*--------------------------------------------------*/
        /* Actualizar Archivo                               */
        /*--------------------------------------------------*/

        updateFile(

            agencyId,

            fileType,

            fileName

        ) {

            const agency = DOM.agencies[agencyId];

            if (!agency) return;

            const file = agency.files[fileType];

            if (!file) return;

            file.status.textContent = "☑";

            file.button.title = fileName;

            this.updateStatus(

                agencyId,

                "Archivos cargados.",

                CSS_CLASSES.FILE_STATUS.SELECTED

            );

        },


        /*--------------------------------------------------*/
        /* Actualizar Estado                                */
        /*--------------------------------------------------*/

        updateStatus(

            agencyId,

            message,

            cssClass

        ) {

            const agency = DOM.agencies[agencyId];

            if (!agency) return;

            agency.status.className =

                `estado ${cssClass}`;

            agency.status.textContent = message;

        },


        /*--------------------------------------------------*/
        /* Procesando                                       */
        /*--------------------------------------------------*/

        processing(agencyId) {

            this.updateStatus(

                agencyId,

                "Procesando...",

                CSS_CLASSES.PROCESS_STATUS.PROCESSING

            );

        },


        /*--------------------------------------------------*/
        /* Correcto                                         */
        /*--------------------------------------------------*/

        success(agencyId) {

            this.updateStatus(

                agencyId,

                "Proceso finalizado.",

                CSS_CLASSES.PROCESS_STATUS.SUCCESS

            );

        },


        /*--------------------------------------------------*/
        /* Error                                            */
        /*--------------------------------------------------*/

        error(agencyId) {

            this.updateStatus(

                agencyId,

                "Ocurrió un error.",

                CSS_CLASSES.PROCESS_STATUS.ERROR

            );

        },


        /*--------------------------------------------------*/
        /* Reiniciar                                        */
        /*--------------------------------------------------*/

        reset() {

            Object.values(DOM.agencies).forEach(

                agency => {

                    agency.status.className =

                        `estado ${CSS_CLASSES.FILE_STATUS.WAITING}`;

                    agency.status.textContent =

                        "Esperando archivos";

                    Object.values(agency.files).forEach(

                        file => {

                            file.status.textContent = "☐";

                            file.button.removeAttribute("title");

                        }

                    );

                }

            );

        }

    }

});

/* ========================================================= */
/* PROGRESS MANAGER                                          */
/* ========================================================= */

const ProgressManager = (() => {

    /*==================================================*/
    /* ACTUALIZAR PROGRESO                              */
    /*==================================================*/

    function update({

        percentage = 0,

        agency = "Esperando...",

        action = "Esperando...",

        current = 0,

        total = 0

    }) {

        percentage = normalizePercentage(percentage);

        DOM.progress.percentage.textContent = `${percentage}%`;

        DOM.progress.car.style.left = `${percentage}%`;

        DOM.progress.currentAgency.textContent = agency;

        DOM.progress.currentAction.textContent = action;

        DOM.progress.counter.textContent =
            `${current} / ${total} archivos`;

        State.setProgress(percentage);

    }


    /*==================================================*/
    /* REINICIAR                                        */
    /*==================================================*/

    function reset() {

        update({

            percentage: 0,

            agency: "Esperando...",

            action: "Seleccione los archivos",

            current: 0,

            total: 0

        });

    }


    /*==================================================*/
    /* FINALIZAR                                        */
    /*==================================================*/

    function complete() {

        update({

            percentage: 100,

            agency: "Finalizado",

            action: "Proceso completado",

            current: AppState.metrics.filesLoaded,

            total: AppState.metrics.filesLoaded

        });

    }


    /*==================================================*/
    /* NORMALIZAR PORCENTAJE                            */
    /*==================================================*/

    function normalizePercentage(value) {

        return Math.max(

            LIMITS.MIN_PROGRESS,

            Math.min(

                LIMITS.MAX_PROGRESS,

                Number(value) || 0

            )

        );

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        update,

        reset,

        complete

    });

})();



/* ========================================================= */
/* DASHBOARD RENDERER                                        */
/* ========================================================= */

const DashboardRenderer = (() => {

    /*==================================================*/
    /* RENDER GENERAL                                   */
    /*==================================================*/

    function render(data) {

        clear();

        if (!data) {

            Logger.warn(
                "No existen datos para construir el Dashboard."
            );

            return;

        }

        Object.values(data).forEach(agency => {

            const report = renderAgency(agency);

            if (report) {

                DOM.app.dashboard.appendChild(report);

            }

        });

    }


    /*==================================================*/
    /* LIMPIAR DASHBOARD                                */
    /*==================================================*/

    function clear() {

        DOM.app.dashboard.replaceChildren();

    }


    /*==================================================*/
    /* RENDER AGENCIA                                   */
    /*==================================================*/

    function renderAgency(agency) {

        Logger.info(

            `Renderizando agencia: ${agency.nombre}`

        );

        const section = document.createElement("section");
        section.className = REPORT_CLASSES.AGENCY;

        const title = document.createElement("h3");
        title.textContent = agency.nombre;
        section.appendChild(title);

        if (!agency.rows || agency.rows.length === 0) {

            const empty = document.createElement("p");
            empty.textContent = "No se encontraron registros para esta agencia.";
            section.appendChild(empty);
            return section;

        }

        const table = document.createElement("table");
        table.className = REPORT_CLASSES.TABLE;
        const headers = Object.keys(agency.rows[0]);
        const head = document.createElement("thead");
        const headRow = document.createElement("tr");

        headers.forEach(header => {

            const cell = document.createElement("th");
            cell.textContent = header;
            headRow.appendChild(cell);

        });

        head.appendChild(headRow);
        table.appendChild(head);

        const body = document.createElement("tbody");

        agency.rows.forEach(row => {

            const tableRow = document.createElement("tr");

            headers.forEach(header => {

                const cell = document.createElement("td");
                cell.textContent = row[header] ?? "";
                tableRow.appendChild(cell);

            });

            body.appendChild(tableRow);

        });

        table.appendChild(body);
        section.appendChild(table);

        return section;

    }


    /*==================================================*/
    /* DESTRUIR                                         */
    /*==================================================*/

    function destroy() {

        clear();

    }


    /*==================================================*/
    /* EXPORTACIÓN                                      */
    /*==================================================*/

    return Object.freeze({

        render,

        clear,

        destroy

    });

})();



/* ========================================================= */
/* CAMBIO DE VISTAS                                          */
/* ========================================================= */

const Views = (() => {

    function cambiarVista(mostrarReporte) {

        DOM.app.reporte.style.display =
            mostrarReporte ? "block" : "none";

        DOM.app.performance.style.display =
            mostrarReporte ? "none" : "block";

        DOM.actions.report.classList.toggle(
            "activo",
            mostrarReporte
        );

        DOM.actions.performance.classList.toggle(
            "activo",
            !mostrarReporte
        );

    }


    function mostrarReporte() {

        cambiarVista(true);

    }


    function mostrarPerformance() {

        cambiarVista(false);

    }


    return Object.freeze({

        mostrarReporte,

        mostrarPerformance

    });

})();



function mostrarReporte() {
    Views.mostrarReporte();
}

function mostrarPerformance() {
    Views.mostrarPerformance();
}
