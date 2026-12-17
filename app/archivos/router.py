"""Endpoints para las operaciones de archivos.

Las rutas solo reciben, validan y delegan: la lógica vive en `app.archivos.service`.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, TypeVar
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.workspace import Workspace, get_workspace
from app.archivos.schemas import ErrorResponse, OutputExtension, OutputName
from app.archivos import service as operations

T = TypeVar("T")

ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    413: {"model": ErrorResponse, "description": "El archivo supera el límite permitido."},
    422: {"model": ErrorResponse, "description": "Archivo o parámetros no válidos."},
    504: {"model": ErrorResponse, "description": "La operación excedió el tiempo permitido."},
}

router = APIRouter(prefix="/files", tags=["Archivos"], responses=ERROR_RESPONSES)

# Tope de operaciones pesadas simultáneas; el resto de peticiones espera su turno.
_slots = asyncio.Semaphore(get_settings().max_concurrent_operations)

WorkspaceDep = Annotated[Workspace, Depends(get_workspace)]
ZipUpload = Annotated[UploadFile, File(description="ZIP con imágenes")]
SingleUpload = Annotated[UploadFile, File(description="Archivo a procesar")]


def _upload_path(upload: UploadFile, directory: Path, default_suffix: str) -> Path:
    """Ruta de guardado con nombre generado por el servidor; del cliente solo se toma la extensión."""
    suffix = Path(upload.filename or "").suffix.lower() or default_suffix
    return directory / f"subida-{uuid4().hex[:8]}{suffix}"


async def _save_upload(upload: UploadFile, target: Path, allowed: set[str]) -> None:
    """Guarda la subida por bloques y corta con 413 al pasar el límite configurado."""
    if target.suffix.lower() not in allowed:
        raise HTTPException(status_code=422, detail="El tipo de archivo no está permitido.")
    limit = get_settings().max_upload_bytes
    size = 0
    with target.open("wb") as destination:
        while chunk := await upload.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(
                    status_code=413, detail=f"El archivo supera el límite de {limit // (1024 * 1024)} MB."
                )
            destination.write(chunk)


def _response(result: Path, workspace: Workspace, background: BackgroundTasks) -> FileResponse:
    workspace.defer_cleanup(background)
    return FileResponse(
        result,
        filename=result.name,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"},
    )


async def _run(operation: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Ejecuta una operación síncrona en el pool de hilos, con tope de concurrencia y tiempo límite."""
    timeout = get_settings().operation_timeout_seconds
    try:
        async with _slots, asyncio.timeout(timeout):
            return await run_in_threadpool(operation, *args, **kwargs)
    except operations.FileOperationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(status_code=504, detail="La operación tardó demasiado y se canceló.") from exc


async def _zip_to_dir(file: UploadFile, root: Path) -> Path:
    archive = root / "upload.zip"
    await _save_upload(file, archive, {".zip"})
    extracted = root / "input"
    extracted.mkdir()
    settings = get_settings()
    await _run(
        operations.extract_zip_safely,
        archive,
        extracted,
        max_entries=settings.max_zip_entries,
        max_uncompressed_bytes=settings.max_zip_uncompressed_bytes,
    )
    archive.unlink()
    return extracted


@router.post("/compress-image", response_class=FileResponse)
async def compress_image(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: SingleUpload,
    request: Request,
    name: OutputName = "imagen_comprimida",
) -> FileResponse:
    form = await request.form()
    if "name" in form and not str(form["name"]).strip():
        raise HTTPException(status_code=422, detail="Indica un nombre de salida válido.")
    source = _upload_path(file, workspace.path, ".jpg")
    await _save_upload(file, source, operations.IMAGE_EXTENSIONS)
    result = await _run(operations.compress_image, source, workspace.path, name)
    return _response(result, workspace, background)


@router.post("/convert-image", response_class=FileResponse)
async def convert_image(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: SingleUpload,
    name: OutputName,
    extension: OutputExtension,
) -> FileResponse:
    source = _upload_path(file, workspace.path, ".jpg")
    await _save_upload(file, source, operations.IMAGE_EXTENSIONS)
    result = await _run(operations.convert_image, source, workspace.path, name, extension)
    return _response(result, workspace, background)


@router.post("/images-to-pdf", response_class=FileResponse)
async def images_to_pdf(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: ZipUpload,
    name: OutputName = "imagenes",
) -> FileResponse:
    source_dir = await _zip_to_dir(file, workspace.path)
    result = await _run(operations.images_to_pdf, source_dir, workspace.path, name)
    return _response(result, workspace, background)


@router.post("/compress-folder", response_class=FileResponse)
async def compress_folder(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: ZipUpload,
    name: OutputName = "imagenes_comprimidas",
) -> FileResponse:
    source_dir = await _zip_to_dir(file, workspace.path)
    result = await _run(operations.compress_images_zip, source_dir, workspace.path, name)
    return _response(result, workspace, background)


@router.post("/folder-to-pdf", response_class=FileResponse)
async def folder_to_pdf(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: ZipUpload,
    name: OutputName = "imagenes",
) -> FileResponse:
    source_dir = await _zip_to_dir(file, workspace.path)
    result = await _run(operations.compress_folder_to_pdf, source_dir, workspace.path, name)
    return _response(result, workspace, background)


@router.post("/word-to-pdf", response_class=FileResponse)
async def word_to_pdf(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: SingleUpload,
    name: Annotated[OutputName, Form()] = "documento",
) -> FileResponse:
    source = _upload_path(file, workspace.path, ".docx")
    await _save_upload(file, source, {".docx"})
    timeout = get_settings().operation_timeout_seconds
    result = await _run(operations.word_to_pdf, source, workspace.path, name, timeout=timeout)
    return _response(result, workspace, background)
