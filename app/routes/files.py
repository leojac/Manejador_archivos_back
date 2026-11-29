"""Endpoints para las operaciones de archivos."""

from pathlib import Path
import shutil
import tempfile
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.services import file_operations as operations

router = APIRouter(prefix="/files", tags=["Archivos"])
MAX_UPLOAD_BYTES = 100 * 1024 * 1024


async def _save_upload(upload: UploadFile, target: Path, allowed: set[str]) -> None:
    if Path(upload.filename or "").suffix.lower() not in allowed:
        raise HTTPException(status_code=422, detail="El tipo de archivo no está permitido.")
    size = 0
    with target.open("wb") as destination:
        while chunk := await upload.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                raise HTTPException(status_code=413, detail="El archivo supera el límite de 100 MB.")
            destination.write(chunk)


def _response(path: Path, background: BackgroundTasks, temp_dir: str) -> FileResponse:
    background.add_task(shutil.rmtree, temp_dir, ignore_errors=True)
    return FileResponse(path, filename=path.name)


async def _run(operation, *args) -> Path:
    try:
        return await run_in_threadpool(operation, *args)
    except operations.FileOperationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/compress-image")
async def compress_image(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=1, max_length=120)] = "imagen_comprimida",
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source = root / (Path(file.filename or "image.jpg").name)
    await _save_upload(file, source, operations.IMAGE_EXTENSIONS)
    result = await _run(operations.compress_image, source, root, name)
    return _response(result, background, temp)


@router.post("/convert-image")
async def convert_image(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=1, max_length=120)],
    extension: Annotated[str, Form()],
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source = root / Path(file.filename or "image.jpg").name
    await _save_upload(file, source, operations.IMAGE_EXTENSIONS)
    result = await _run(operations.convert_image, source, root, name, extension)
    return _response(result, background, temp)


async def _zip_to_dir(file: UploadFile, root: Path) -> Path:
    archive = root / "upload.zip"
    await _save_upload(file, archive, {".zip"})
    extracted = root / "input"
    extracted.mkdir()
    await _run(operations.extract_zip_safely, archive, extracted)
    archive.unlink()
    return extracted


@router.post("/images-to-pdf")
async def images_to_pdf(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File(description="ZIP con imágenes")],
    name: Annotated[str, Form(min_length=1, max_length=120)] = "imagenes",
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source_dir = await _zip_to_dir(file, root)
    result = await _run(operations.images_to_pdf, source_dir, root, name)
    return _response(result, background, temp)


@router.post("/compress-folder")
async def compress_folder(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File(description="ZIP con imágenes")],
    name: Annotated[str, Form(min_length=1, max_length=120)] = "imagenes_comprimidas",
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source_dir = await _zip_to_dir(file, root)
    result = await _run(operations.compress_images_zip, source_dir, root, name)
    return _response(result, background, temp)


@router.post("/folder-to-pdf")
async def folder_to_pdf(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File(description="ZIP con imágenes")],
    name: Annotated[str, Form(min_length=1, max_length=120)] = "imagenes",
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source_dir = await _zip_to_dir(file, root)
    result = await _run(operations.compress_folder_to_pdf, source_dir, root, name)
    return _response(result, background, temp)


@router.post("/word-to-pdf")
async def word_to_pdf(
    background: BackgroundTasks,
    file: Annotated[UploadFile, File()],
    name: Annotated[str, Form(min_length=1, max_length=120)] = "documento",
):
    temp = tempfile.mkdtemp(prefix="manejador-")
    root = Path(temp)
    source = root / Path(file.filename or "document.docx").name
    await _save_upload(file, source, {".docx"})
    result = await _run(operations.word_to_pdf, source, root, name)
    return _response(result, background, temp)
