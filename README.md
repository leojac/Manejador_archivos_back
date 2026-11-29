# Manejador de archivos

Backend HTTP con FastAPI que expone las operaciones de imagen, PDF y Word que antes estaban conectadas a la interfaz de escritorio.

## Iniciar

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

La documentación interactiva queda en `http://127.0.0.1:8000/docs` y la salud en `/health`.

## Operaciones

- `POST /api/v1/files/compress-image`: una imagen, responde JPG.
- `POST /api/v1/files/convert-image`: una imagen y extensión `.ico`, `.png`, `.jpg` o `.jpeg`.
- `POST /api/v1/files/images-to-pdf`: archivo ZIP con imágenes, responde PDF.
- `POST /api/v1/files/compress-folder`: ZIP con imágenes, responde ZIP con imágenes optimizadas.
- `POST /api/v1/files/folder-to-pdf`: ZIP con imágenes, responde PDF optimizado.
- `POST /api/v1/files/word-to-pdf`: documento DOCX, responde PDF.

Los archivos se suben por multipart/form-data (límite 100 MB) y los resultados se descargan en la respuesta. Para convertir Word a PDF, `docx2pdf` necesita Microsoft Word en Windows/macOS; en Linux se requiere LibreOffice instalado.
