import threading
import time
import webbrowser
import socket
import sys
import os

# Evitar problemas de consola al usar PyInstaller --noconsole
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")

if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import uvicorn
from backend.main import app


def iniciar_backend():
    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=False,
        log_config=None
    )


def esperar_servidor(host="127.0.0.1", port=8000, timeout=30):
    inicio = time.time()

    while time.time() - inicio < timeout:
        try:
            with socket.create_connection((host, port), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)

    return False


if __name__ == "__main__":

    servidor = threading.Thread(
        target=iniciar_backend,
        daemon=True
    )

    servidor.start()

    if esperar_servidor():

        webbrowser.open("http://127.0.0.1:8000")

        while True:
            time.sleep(1)

    else:
        sys.exit(1)