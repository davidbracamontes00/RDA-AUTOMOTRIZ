/* ========================================================= */
/* DISPATCHER.JS                                             */
/* Bus de eventos de la aplicación                           */
/* ========================================================= */

const Dispatcher = (() => {

    /*======================================================*/
    /* HANDLERS REGISTRADOS                                 */
    /*======================================================*/

    const handlers = new Map();


    /*======================================================*/
    /* REGISTRAR HANDLER                                    */
    /*======================================================*/

    function register(action, handler) {

        if (!action) {

            throw new Error(
                "Dispatcher: acción no válida."
            );

        }

        if (!handler) {

            throw new Error(
                `Dispatcher: handler no definido para '${action}'.`
            );

        }

        if (typeof handler.execute !== "function") {

            throw new Error(
                `Dispatcher: el handler '${action}' debe implementar execute().`
            );

        }

        handlers.set(action, handler);

        Logger.debug(
            `Handler registrado: ${action}`
        );

    }


    /*======================================================*/
    /* EJECUTAR ACCIÓN                                      */
    /*======================================================*/

    async function dispatch(action, payload = {}) {

        const handler = handlers.get(action);

        if (!handler) {

            throw new Error(
                `Dispatcher: no existe handler para '${action}'.`
            );

        }

        Logger.debug(
            `Dispatch → ${action}`,
            payload
        );

        return await handler.execute(payload);

    }


    /*======================================================*/
    /* EXISTE ACCIÓN                                        */
    /*======================================================*/

    function has(action) {

        return handlers.has(action);

    }


    /*======================================================*/
    /* ELIMINAR HANDLER                                     */
    /*======================================================*/

    function unregister(action) {

        handlers.delete(action);

    }


    /*======================================================*/
    /* LIMPIAR TODOS                                        */
    /*======================================================*/

    function clear() {

        handlers.clear();

    }


    /*======================================================*/
    /* EXPORTACIÓN                                          */
    /*======================================================*/

    return Object.freeze({

        register,

        dispatch,

        has,

        unregister,

        clear

    });

})();