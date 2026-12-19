# Manejador de archivos

Backend HTTP con FastAPI que expone las operaciones de imagen, PDF y Word que antes estaban conectadas a la interfaz de escritorio. Sigue el [estándar de backend](docs/estandares-backend.md).

## Iniciar

Requisitos: Python 3.13 o superior y Node.js/npm. Desde PowerShell, en la carpeta del proyecto.

La primera vez:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
python -m pip install -r requirements-dev.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }   # no sobrescribe tu .env
npm install                                              # instala los hooks de git
npm run dev
```

Las siguientes veces:

```powershell
npm run dev
```

Antes de subir cambios:

```powershell
npm run verify
```

Si PowerShell bloquea la activación, ejecuta `Set-ExecutionPolicy -Scope Process RemoteSigned` y vuelve a intentar.

La documentación interactiva (desactivada con `APP_ENV=production`) queda en [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). La API responde en el puerto 8000 por defecto; puedes comprobar que inició con:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
# Respuesta esperada: una columna "status" con el valor "ok"
```

Después de traer cambios en `requirements*.txt`, repite `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`: `npm install` no instala los paquetes de Python.

`GET /ready` indica además si puede escribir temporales. Para detener el servidor, presiona `Ctrl+C` en la terminal donde ejecutaste `npm run dev`.

## Probar una operación

También puedes probar las rutas desde Swagger: abre `/docs`, despliega una operación, selecciona **Try it out**, carga el archivo y pulsa **Execute**. Para probar desde PowerShell con cURL, usa una imagen local:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/files/compress-image -F "file=@.\foto.png" -F "name=chica" --output .\chica.jpg
```

Para convertir a PDF, prepara un ZIP con imágenes y ejecuta:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/files/images-to-pdf -F "file=@.\fotos.zip" -F "name=album" --output .\album.pdf
```

Las pruebas automatizadas se ejecutan con `npm run test`; para ver cobertura usa `npm run test:cov`. Antes de integrar cambios, ejecuta `npm run verify`.

## Docker

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }   # opcional: APP_PORT, APP_CORS_ORIGINS, INSTALL_LIBREOFFICE…
docker compose -f docker-compose.prod.yml up --build
Invoke-RestMethod http://127.0.0.1:8000/health
```

La API queda en el puerto `APP_PORT` del host (8000 por defecto; dentro del contenedor siempre es 8000). La imagen corre con `APP_ENV=production` (sin `/docs`) y acepta CORS desde el front en local (`http://localhost:5174`) y en Docker (`http://localhost:8084`). Para convertir Word a PDF dentro del contenedor, construye con `INSTALL_LIBREOFFICE=true` en `.env` (la imagen crece unos 500 MB).

## Operaciones

- `POST /api/v1/files/compress-image`: una imagen y `max_side` opcional (16–10000 px); responde la imagen optimizada en su mismo formato (JPG, PNG o WebP; BMP y TIFF pasan a JPG). Si optimizarla no reduce el peso, devuelve el original.
- `POST /api/v1/files/convert-image`: una imagen y extensión `.ico`, `.png`, `.jpg`, `.jpeg` o `.webp` (PNG y WebP conservan la transparencia).
- `POST /api/v1/files/images-to-pdf`: carpeta o ZIP con imágenes, responde PDF.
- `POST /api/v1/files/compress-folder`: carpeta o ZIP con imágenes y `max_side` opcional; responde un ZIP con cada imagen optimizada como en `compress-image`, conservando las subcarpetas.
- `POST /api/v1/files/standardize-folder`: carpeta o ZIP con imágenes y `extension` (`.jpg`, `.png` o `.webp`); responde un ZIP con todas en ese formato. Las que ya lo tenían se copian sin tocar; al pasar a JPG lo transparente queda blanco.
- `POST /api/v1/files/folder-to-pdf`: carpeta o ZIP con imágenes, responde PDF optimizado.
- `POST /api/v1/files/word-to-pdf`: documento DOCX, responde PDF.

Las operaciones de carpeta reciben un ZIP en `file` o las imágenes de una carpeta en `files` (varias partes con el mismo nombre de campo); el nombre de archivo de cada parte es su ruta relativa (`viaje/playa/foto.jpg`) y con él se rehacen las subcarpetas. Se rechazan rutas con `..` o unidades, y aplican los mismos límites que a un ZIP (`APP_MAX_ZIP_ENTRIES`, `APP_MAX_UPLOAD_MB` sobre el total).

Los archivos se suben por multipart/form-data y los resultados se descargan en la respuesta. Todo error (incluidos 404, 422 y 500) responde `{"detail": "texto", "request_id": "..."}`; el mismo `request_id` va en la cabecera `X-Request-ID` y en los logs, y sirve para dar soporte. Errores: `411` si la petición no declara su tamaño, `413` si el archivo supera el límite, `422` si el archivo o los parámetros no son válidos y `504` si la operación excede el tiempo permitido. Para convertir Word a PDF, `docx2pdf` necesita Microsoft Word en Windows/macOS; en Linux se requiere LibreOffice instalado. La conversión corre en un proceso aparte con el mismo tiempo límite de las demás operaciones (`APP_OPERATION_TIMEOUT_SECONDS`).

## Configuración

Todas las variables son opcionales y se documentan en [.env.example](.env.example): `APP_ENV`, `APP_CORS_ORIGINS`, `APP_MAX_UPLOAD_MB`, `APP_MAX_ZIP_ENTRIES`, `APP_MAX_ZIP_UNCOMPRESSED_MB`, `APP_OPERATION_TIMEOUT_SECONDS`, `APP_MAX_CONCURRENT_OPERATIONS`, `APP_LOG_LEVEL`, `APP_HOST` y `APP_PORT` (más `INSTALL_LIBREOFFICE`, solo para construir la imagen de Docker). Se leen del entorno y de `.env` con `pydantic-settings`; un valor inválido impide arrancar. En producción (`APP_ENV=production`) se rechaza CORS con `*`.

## Dependencias

Se editan `requirements.in` y `requirements-dev.in`, y se regeneran los candados (versiones exactas con hashes):

```powershell
pip install uv
uv pip compile requirements.in --universal --generate-hashes --python-version 3.13 -o requirements.txt
uv pip compile requirements-dev.in --universal --generate-hashes --python-version 3.13 -o requirements-dev.txt
```

## Verificar antes de subir

```powershell
npm run check    # rápido: compilación, ruff, mypy y reglas del estándar (pre-commit)
npm run verify   # completo: lo anterior + pytest con cobertura mínima de 80 % (pre-push y CI)
```

`npm run verify` reproduce lo que corre la CI, así que no hace falta subir para ver los errores. Primero revisa que el entorno tenga los paquetes en la versión del candado y, si no, se detiene; después ejecuta todos los pasos aunque alguno falle y termina con un resumen. Comprueba:

- herramientas instaladas y archivos obligatorios;
- compilación, `ruff` y su formato;
- que todo módulo de `app/` esté en la lista de `mypy` (y que ninguna entrada apunte a un archivo borrado) y `mypy`;
- que cada variable `APP_*` que lee `app/core/config.py` esté en `.env.example`;
- reglas del estándar: sin `print`, sin `os.environ`/`os.getenv` fuera de `config.py`, sin `shell=True` ni `except` mudos;
- que no haya `.env`, llaves, `.venv` ni `__pycache__` versionados;
- auditoría de dependencias con `pip-audit` (solo en `npm run verify`; necesita red);
- `pytest` con cobertura de ramas.

Comandos sueltos: `npm run lint`, `npm run typecheck`, `npm run test`, `npm run test:cov`.

## Estructura

```text
app/main.py          App, CORS y routers.
app/archivos/        Función del producto: router.py (HTTP), schemas.py y service.py (imagen, PDF y Word).
app/core/            Configuración (config.py), errores (errors.py), /health y /ready (health.py), logs JSON (logs.py), límite de subida (limits.py) y directorio temporal por petición (workspace.py).
tests/               Espejo de app/: archivos y core.
scripts/             verify.py (verificación) y py.mjs (lanzador con .venv).
docs/                Estándar de backend.
```

## Seguridad: qué aplica

Esta API **no tiene autenticación**: está pensada para usarse desde una red interna o detrás de un proxy que autentique. Si se expone a internet, hay que añadir autenticación y autorización (ASVS V6 a V8) antes de publicarla. Por lo mismo no hay pruebas de acceso sin permiso.
