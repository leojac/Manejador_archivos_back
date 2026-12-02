# Manejador de archivos

Backend HTTP con FastAPI que expone las operaciones de imagen, PDF y Word que antes estaban conectadas a la interfaz de escritorio. Sigue el [estándar de backend](docs/estandares-backend.md).

## Iniciar

Requisitos: Python 3.13 o superior y Node.js/npm. Desde PowerShell, en la carpeta del proyecto:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env   # opcional: ajusta límites y orígenes CORS
npm install                   # instala los hooks de git (script prepare)
npm run dev                   # o: uvicorn app.main:app --reload
```

La documentación interactiva queda en [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). La API responde en el puerto 8000 por defecto; puedes comprobar que inició con:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
# Respuesta esperada: @{status=ok}
```

Para detener el servidor, presiona `Ctrl+C` en la terminal donde ejecutaste `npm run dev`.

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

## Operaciones

- `POST /api/v1/files/compress-image`: una imagen, responde JPG.
- `POST /api/v1/files/convert-image`: una imagen y extensión `.ico`, `.png`, `.jpg` o `.jpeg`.
- `POST /api/v1/files/images-to-pdf`: archivo ZIP con imágenes, responde PDF.
- `POST /api/v1/files/compress-folder`: ZIP con imágenes, responde ZIP con imágenes optimizadas.
- `POST /api/v1/files/folder-to-pdf`: ZIP con imágenes, responde PDF optimizado.
- `POST /api/v1/files/word-to-pdf`: documento DOCX, responde PDF.

Los archivos se suben por multipart/form-data y los resultados se descargan en la respuesta. Errores: `413` si el archivo supera el límite, `422` si el archivo o los parámetros no son válidos y `504` si la operación excede el tiempo permitido. Para convertir Word a PDF, `docx2pdf` necesita Microsoft Word en Windows/macOS; en Linux se requiere LibreOffice instalado.

## Configuración

Todas las variables son opcionales y se documentan en [.env.example](.env.example): `APP_ENV`, `APP_CORS_ORIGINS`, `APP_MAX_UPLOAD_MB`, `APP_MAX_ZIP_ENTRIES`, `APP_MAX_ZIP_UNCOMPRESSED_MB`, `APP_OPERATION_TIMEOUT_SECONDS`, `APP_MAX_CONCURRENT_OPERATIONS`, `APP_LOG_LEVEL`, `APP_HOST` y `APP_PORT`. En producción (`APP_ENV=production`) se rechaza CORS con `*`.

## Verificar antes de subir

```powershell
npm run check    # rápido: compilación, ruff, mypy y reglas del estándar (pre-commit)
npm run verify   # completo: lo anterior + pytest con cobertura mínima de 65 % (pre-push y CI)
```

`npm run verify` reproduce lo que corre la CI, así que no hace falta subir para ver los errores. Ejecuta todos los pasos aunque alguno falle y termina con un resumen. Comprueba:

- herramientas instaladas y archivos obligatorios;
- compilación y `ruff`;
- que todo módulo de `app/` esté en la lista de `mypy` (y que ninguna entrada apunte a un archivo borrado) y `mypy`;
- que cada variable `APP_*` que lee `app/core/config.py` esté en `.env.example`;
- reglas del estándar: sin `print`, sin `os.environ`/`os.getenv` fuera de `config.py`, sin `shell=True` ni `except` mudos;
- que no haya `.env`, llaves, `.venv` ni `__pycache__` versionados;
- `pytest` con cobertura de ramas.

Comandos sueltos: `npm run lint`, `npm run typecheck`, `npm run test`, `npm run test:cov`.

## Estructura

```text
app/main.py          App, CORS, /health y handler global de errores.
app/routes/          Endpoints HTTP: reciben, validan y delegan.
app/schemas/         Contratos de entrada y salida.
app/services/        Operaciones de imagen, PDF y Word.
app/core/            Configuración (config.py) y directorio temporal por petición (workspace.py).
tests/               Espejo de app/: core, routes y services.
scripts/             verify.py (verificación) y py.mjs (lanzador con .venv).
docs/                Estándar de backend.
```
