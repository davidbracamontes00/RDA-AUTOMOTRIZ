# RDA Sales

Aplicación FastAPI para procesar reportes Excel de afluencia y Performance. La lógica de clasificación y cálculo existente se conserva. Cada ejecución de afluencia guarda un reporte independiente, y la URL de descarga de la respuesta apunta únicamente a ese reporte.

## Marcas, agencias y gerentes

La interfaz incluye las marcas **MG** y **Jetour** en el menú lateral. Cada marca conserva su propia configuración en el navegador; puedes agregar o quitar agencias y gerentes sin modificar código.

- Cada gerente se configura con su nombre y una inicial única dentro de la agencia.
- Si una agencia tiene un solo gerente, todos los asesores se asignan a esa persona, aunque su inicial no coincida. Si hay varios, se usa la inicial del asesor; si no coincide, aparece como **Sin gerente**.
- Los cambios de agencias y gerentes se guardan automáticamente en el almacenamiento local del navegador y se conservan al volver a abrir la aplicación en ese mismo navegador/perfil.
- Para procesar afluencia, una agencia seleccionada debe incluir Fuentes, Citas y Demos. Las agencias sin archivos no se incluyen en el reporte.
- La configuración del navegador no sustituye un respaldo administrativo; usa **Restablecer marca** para volver a los valores iniciales.

## Ejecución local

Requiere Python 3.11 o posterior (64 bits recomendado).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python launcher.py
```

El lanzador local abre el navegador y mantiene el backend en `127.0.0.1:8000`. Para ejecutarlo como servidor de desarrollo sin abrir navegador:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

No utilices `--reload` en el servicio de producción.

## Ejecución con Docker

Docker ejecuta la misma aplicación con Python y todas sus dependencias dentro de un contenedor. Los reportes y logs permanecen en las carpetas locales `output/` y `logs/`, por lo que no se pierden al actualizar o recrear el contenedor.

1. Instala y abre Docker Desktop. En Windows se recomienda usar contenedores Linux y el backend WSL 2.
2. Copia `.env.example` a `.env` si necesitas cambiar el puerto o el límite de carga:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Desde la raíz del proyecto, construye e inicia el servicio:

   ```powershell
   docker compose up --build -d
   ```

4. Abre `http://localhost:8000` y comprueba el estado en `http://localhost:8000/health`.

Comandos cotidianos:

```powershell
# Ver el estado y los logs del contenedor.
docker compose ps
docker compose logs --follow

# Detener el servicio sin borrar reportes ni logs.
docker compose down

# Actualizar el código y reconstruir la imagen.
docker compose up --build -d
```

No uses `docker compose down --volumes`: los datos del proyecto se guardan como carpetas del equipo anfitrión, pero esa opción puede eliminar volúmenes adicionales si se añaden en el futuro. Para exponer el sistema a otros usuarios, publica el puerto únicamente en una red autorizada y coloca un proxy HTTPS corporativo delante del contenedor.

## Rutas de datos y límites

Las carpetas predeterminadas son `output/reportes/` y `logs/`, relativas a la raíz del proyecto. Pueden cambiarse con variables de entorno:

| Variable | Predeterminado | Uso |
|---|---|---|
| `RDA_REPORTS_DIR` | `<proyecto>/output/reportes` | Archivo histórico de reportes finales |
| `RDA_LOG_DIR` | `<proyecto>/logs` | Logs rotativos del backend |
| `RDA_MAX_UPLOAD_MB` | `25` | Máximo por archivo; máximo total por solicitud = 36 veces este valor (12 agencias × 3 archivos) |
| `RDA_MAX_CONCURRENT_PROCESSES` | `2` | Máximo de solicitudes pesadas procesadas a la vez por instancia |
| `RDA_MAX_QUEUED_PROCESSES` | `10` | Máximo de solicitudes adicionales esperando turno |
| `RDA_PROCESS_QUEUE_TIMEOUT_SECONDS` | `180` | Máximo que una solicitud espera un turno; al vencer, responde HTTP 503 con `Retry-After` |

Se aceptan `.xlsx` y `.xls`; se valida extensión, firma y tamaño en el backend. El límite total de la solicitud también se aplica durante la recepción, incluso si el cliente no envía `Content-Length`. Las solicitudes pesadas de Afluencia y Performance comparten un límite de concurrencia: las adicionales esperan turno hasta el máximo de cola y tiempo configurados. Si se llena la cola o vence la espera, el servidor responde HTTP 503 con `Retry-After`, sin iniciar esa solicitud. El análisis Excel se ejecuta fuera del hilo del servidor web, para que la interfaz y las descargas sigan respondiendo. Cada instancia aplica sus propios límites; con varios workers o réplicas, la concurrencia y la cola totales son los límites multiplicados por el número de procesos. Por eso la configuración de servidor incluida mantiene un worker. Los archivos de entrada se cierran al finalizar cada solicitud y los reportes se publican cuando el Excel ya quedó completo. Los reportes finales se conservan; planifica respaldo y retención en el servidor.

## Solicitudes simultáneas

La pestaña muestra el estado mientras espera y recibe el resultado; puedes dejarla abierta durante el proceso. Para evitar que varias cargas pesadas saturen el servidor, Afluencia y Performance comparten un límite de procesamiento. Con los valores predeterminados, RDA procesa hasta dos solicitudes a la vez y deja hasta diez en espera, durante un máximo de 180 segundos. Si la cola se llena o se vence ese plazo, devuelve **HTTP 503** y recomienda volver a intentar en 30 segundos; esa solicitud no se procesa y la interfaz no la reenvía automáticamente.

Cada envío genera su propio resultado y el enlace se entrega cuando el archivo Excel ya está completo. Si el servidor devuelve un error, la interfaz muestra el folio de solicitud para buscarlo en `logs/rda_sales.log`. Si cambias los valores de concurrencia, cola o espera, ajústalos tanto en `.env` como en la configuración del servidor.

## Instalación en Windows Server

Usa una cuenta de servicio dedicada y limita permisos: lectura/ejecución del proyecto y escritura únicamente en las carpetas de reportes y logs. No ejecutes el servicio como administrador.

1. Instala Python x64 3.11 o 3.12 desde la distribución aprobada por TI; marca la instalación para todos los usuarios o registra la ruta del ejecutable.
2. Copia el proyecto a una carpeta fija, por ejemplo `C:\RDA_SALES`. No copies `build/` ni `dist/` como parte del servidor Python.
3. Crea datos persistentes fuera del árbol servido por la aplicación, por ejemplo `C:\RDAData\reportes` y `C:\RDAData\logs`. Otorga escritura a la cuenta de servicio y acceso solo a administradores/usuarios autorizados.
4. En PowerShell elevado para preparar la instalación:

   ```powershell
   Set-Location C:\RDA_SALES
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   New-Item -ItemType Directory -Force C:\RDAData\reportes, C:\RDAData\logs
   ```

5. Comprueba primero el servicio manualmente, bajo la misma identidad y variables que usarás en el servicio:

   ```powershell
   $env:RDA_REPORTS_DIR = 'C:\RDAData\reportes'
   $env:RDA_LOG_DIR = 'C:\RDAData\logs'
   $env:RDA_MAX_UPLOAD_MB = '25'
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --workers 1
   ```

   Desde el servidor, comprueba `http://127.0.0.1:8000/health` y carga un juego de Excel real. Detén Uvicorn con `Ctrl+C` antes de instalar el servicio.

6. Instala NSSM desde su distribución aprobada por TI y guárdalo en una ruta permanente, por ejemplo `C:\Tools\nssm\win64\nssm.exe`. En la consola de administración de NSSM configura:

   - **Application path:** `C:\RDA_SALES\.venv\Scripts\python.exe`
   - **Startup directory:** `C:\RDA_SALES`
   - **Arguments:** `-m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --workers 1`
   - **Environment:** `RDA_REPORTS_DIR=C:\RDAData\reportes`, `RDA_LOG_DIR=C:\RDAData\logs`, `RDA_MAX_UPLOAD_MB=25`
   - **Log on:** la cuenta de servicio dedicada.
   - **Startup type:** Automatic (Delayed Start); configura recuperación/reinicio del servicio ante fallo.

   Alternativamente, desde una consola elevada, el comando base es:

   ```cmd
   C:\Tools\nssm\win64\nssm.exe install RdaSales "C:\RDA_SALES\.venv\Scripts\python.exe" "-m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --proxy-headers --forwarded-allow-ips 127.0.0.1 --workers 1"
   C:\Tools\nssm\win64\nssm.exe set RdaSales AppDirectory C:\RDA_SALES
   ```

   Configura la identidad, variables, inicio automático y recuperación en la consola NSSM antes de iniciar el servicio. Comprueba `/health`, los permisos de logs/reportes y los logs del servicio tras reiniciar Windows.

## Nginx, red y HTTPS

El ejemplo está en [`nginx/rda-sales.conf`](nginx/rda-sales.conf). Cópialo o inclúyelo desde el bloque `http {}` de `nginx.conf`, cambia `rda.empresa.com` por el dominio asignado y valida la configuración con `nginx -t`. Nginx debe escuchar en las interfaces necesarias; Uvicorn permanece unido únicamente a `127.0.0.1:8000`.

- Abre en Windows Firewall solo el puerto asignado para HTTP/HTTPS desde las redes autorizadas. No abras el puerto 8000; no debe ser accesible desde otros equipos.
- Para pruebas internas, se puede publicar HTTP en una red empresarial controlada.
- Para HTTPS, instala el certificado y la clave privada entregados por TI en una ubicación protegida, configura las rutas en el bloque HTTPS comentado y habilítalo. Configura la redirección de HTTP a HTTPS después de verificar el certificado.
- Si TI aprueba Nginx para Windows, también puede registrarse `nginx.exe` como servicio NSSM: aplicación `C:\nginx\nginx.exe`, directorio inicial `C:\nginx` y argumentos vacíos. Habilita inicio automático y recuperación; valida `nginx -t` y arranque tras reiniciar el servidor.
- Comprueba desde otra computadora autorizada `/health`, la interfaz, una carga y la descarga del reporte. Verifica también reinicio automático, permisos, logs y respaldo de `C:\RDAData\reportes`.

**Nota sobre Windows:** la documentación oficial de Nginx califica su versión Windows como beta, indica que el rendimiento/escalabilidad no deben darse por esperados y que se ejecuta como aplicación de consola, no como servicio. Para una instalación empresarial con SLA, confirma esta limitación con TI; la opción de menor riesgo es ejecutar Nginx en Linux o usar el reverse proxy Windows soportado por la empresa (por ejemplo IIS/ARR). El ejemplo Windows se proporciona para la arquitectura solicitada, no sustituye una validación operativa del entorno.

## Seguridad y operación

- No se implementa login, tal como se solicitó. Sin embargo, cualquier persona que alcance la URL puede procesar archivos y consumir recursos. Mantén el servicio en una red controlada o limita el acceso en el firewall/reverse proxy; no publiques una aplicación sin autenticación en Internet abierta.
- No montes `backend`, `templates`, `output` ni `logs` como contenido estático. El backend solo sirve `frontend` y `assets`; las descargas pasan por una ruta que valida el nombre generado y la ubicación del reporte.
- Los errores técnicos se escriben en `rda_sales.log`; el cliente recibe mensajes genéricos. El log rota a cinco archivos de 5 MB.
- Supervisa el espacio disponible, aplica actualizaciones de seguridad de Python/dependencias y conserva respaldos según las políticas de la empresa.

## Comprobación de concurrencia

Con el servidor activo, instala `requirements-dev.txt` en una máquina de pruebas. Para probar con archivos sintéticos que siguen las filas de encabezado que espera la aplicación:

```powershell
python -m pip install -r requirements-dev.txt
python scripts/test_concurrency.py --url http://127.0.0.1:8000 --sample
```

El modo `--sample` genera cinco lotes sintéticos con marcadores diferentes y comprueba que cada Excel descargado contenga el marcador de su solicitud.

Para probar con archivos reales representativos, ejecuta:

```powershell
python scripts/test_concurrency.py --url http://127.0.0.1:8000 `
  --file fuentes_1=C:\pruebas\fuentes.xlsx `
  --file citas_1=C:\pruebas\citas.xlsx `
  --file demos_1=C:\pruebas\demos.xlsx
```

Agrega los demás campos con `--file fuentes_2=...`, `citas_2`, `demos_2`, etc. El script comprueba que las cinco solicitudes finalicen, reciban URL distintas y descarguen un Excel válido. Repite con datasets identificables distintos para confirmar que los resultados corresponden a cada envío; envía también un archivo inválido y confirma que el servicio continúa operativo y que no queda un reporte parcial.

La prueba de carga requiere archivos Excel válidos según el formato de negocio y debe hacerse en el servidor de pruebas; no se incluyen datos empresariales de muestra en el repositorio.
