"""Endpoints para las operaciones de archivos.

Las rutas solo reciben, validan y delegan: la lógica vive en `app.archivos.service`.
"""

import asyncio
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Annotated, Any, TypeVar
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.workspace import Workspace, get_workspace
from app.archivos.schemas import ErrorResponse, MaxSide, OutputExtension, OutputName, StandardExtension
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
OptionalZip = Annotated[UploadFile | None, File(description="ZIP con imágenes (o bien `files`)")]
FolderUpload = Annotated[
    list[UploadFile] | None,
    File(description="Imágenes de una carpeta (o bien `file`); el nombre de cada una es su ruta relativa"),
]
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


def _relative_path(filename: str) -> Path:
    """Ruta relativa dentro de la carpeta subida, sin `..`, unidades ni rutas absolutas."""
    parts = [part for part in PurePosixPath(filename.replace("\\", "/")).parts if part not in {"", ".", "..", "/"}]
    if not parts or any(":" in part for part in parts):
        raise HTTPException(status_code=422, detail="La carpeta contiene una ruta no permitida.")
    return Path(*parts)


async def _folder_to_dir(files: list[UploadFile], root: Path) -> Path:
    """Guarda las imágenes de una carpeta conservando sus subcarpetas, con los mismos límites que un ZIP."""
    if len(files) > get_settings().max_zip_entries:
        raise HTTPException(status_code=422, detail="La carpeta excede los límites de archivos permitidos.")
    folder = root / "input"
    folder.mkdir()
    base = folder.resolve()
    for upload in files:
        target = folder / _relative_path(upload.filename or "")
        if not target.resolve().is_relative_to(base) or target.exists():
            raise HTTPException(status_code=422, detail="La carpeta contiene una ruta no permitida.")
        target.parent.mkdir(parents=True, exist_ok=True)
        await _save_upload(upload, target, operations.IMAGE_EXTENSIONS)
    return folder


async def _images_dir(file: UploadFile | None, files: list[UploadFile] | None, root: Path) -> Path:
    """Las operaciones de carpeta aceptan un ZIP (`file`) o los archivos de una carpeta (`files`)."""
    if files:
        return await _folder_to_dir(files, root)
    if file:
        return await _zip_to_dir(file, root)
    raise HTTPException(status_code=422, detail="Sube un ZIP o elige una carpeta con imágenes.")


@router.post("/compress-image", response_class=FileResponse)
async def compress_image(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: SingleUpload,
    request: Request,
    name: OutputName = "imagen_comprimida",
    max_side: MaxSide = None,
) -> FileResponse:
    form = await request.form()
    if "name" in form and not str(form["name"]).strip():
        raise HTTPException(status_code=422, detail="Indica un nombre de salida válido.")
    source = _upload_path(file, workspace.path, ".jpg")
    await _save_upload(file, source, operations.IMAGE_EXTENSIONS)
    result = await _run(operations.compress_image, source, workspace.path, name, max_side)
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
    file: OptionalZip = None,
    files: FolderUpload = None,
    name: OutputName = "imagenes",
) -> FileResponse:
    source_dir = await _images_dir(file, files, workspace.path)
    result = await _run(operations.images_to_pdf, source_dir, workspace.path, name)
    return _response(result, workspace, background)


@router.post("/compress-folder", response_class=FileResponse)
async def compress_folder(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: OptionalZip = None,
    files: FolderUpload = None,
    name: OutputName = "imagenes_comprimidas",
    max_side: MaxSide = None,
) -> FileResponse:
    source_dir = await _images_dir(file, files, workspace.path)
    result = await _run(operations.compress_images_zip, source_dir, workspace.path, name, max_side)
    return _response(result, workspace, background)


@router.post("/standardize-folder", response_class=FileResponse)
async def standardize_folder(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    extension: StandardExtension,
    file: OptionalZip = None,
    files: FolderUpload = None,
    name: OutputName = "imagenes_estandarizadas",
) -> FileResponse:
    source_dir = await _images_dir(file, files, workspace.path)
    result = await _run(operations.standardize_folder, source_dir, workspace.path, name, extension)
    return _response(result, workspace, background)


@router.post("/folder-to-pdf", response_class=FileResponse)
async def folder_to_pdf(
    background: BackgroundTasks,
    workspace: WorkspaceDep,
    file: OptionalZip = None,
    files: FolderUpload = None,
    name: OutputName = "imagenes",
) -> FileResponse:
    source_dir = await _images_dir(file, files, workspace.path)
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
