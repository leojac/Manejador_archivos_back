"""Operaciones de imagen, PDF y documentos que antes ejecutaba la interfaz de escritorio."""

import logging
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
import zlib

from PIL import Image, UnidentifiedImageError
import img2pdf

logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
OUTPUT_IMAGE_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP", ".ico": "ICO"}
# El tipo real lo decide el contenido: Pillow solo intenta abrir estos formatos.
INPUT_IMAGE_FORMATS = ("JPEG", "PNG", "BMP", "TIFF", "WEBP")
TRANSPARENT_FORMATS = {".png", ".webp", ".ico"}


class FileOperationError(ValueError):
    """Error esperado al validar o procesar un archivo."""


def _safe_name(name: str) -> str:
    cleaned = Path(name).name.strip().replace("..", "_")
    if not cleaned or cleaned in {".", ".."}:
        raise FileOperationError("Indica un nombre de salida válido.")
    return Path(cleaned).stem


def _images(directory: Path) -> list[Path]:
    return sorted(p for p in directory.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)


def _has_transparency(image: Image.Image) -> bool:
    return "A" in image.getbands() or "transparency" in image.info


def compress_image(source: Path, output_dir: Path, name: str) -> Path:
    output = output_dir / f"{_safe_name(name)}.jpg"
    try:
        with Image.open(source, formats=INPUT_IMAGE_FORMATS) as image:
            image.convert("RGB").save(output, "JPEG", optimize=True, quality=50)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise FileOperationError("El archivo no es una imagen válida.") from exc
    return output


def convert_image(source: Path, output_dir: Path, name: str, extension: str) -> Path:
    extension = extension.lower()
    if extension not in OUTPUT_IMAGE_FORMATS:
        raise FileOperationError("Formato no permitido. Usa .ico, .png, .jpg, .jpeg o .webp.")
    output = output_dir / f"{_safe_name(name)}{extension}"
    try:
        with Image.open(source, formats=INPUT_IMAGE_FORMATS) as image:
            keep_alpha = extension == ".ico" or (extension in TRANSPARENT_FORMATS and _has_transparency(image))
            converted = image.convert("RGBA" if keep_alpha else "RGB")
            if extension == ".ico":
                converted.save(output, sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])
            else:
                converted.save(output, OUTPUT_IMAGE_FORMATS[extension], optimize=True, quality=85)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise FileOperationError("No se pudo convertir la imagen.") from exc
    return output


def images_to_pdf(source_dir: Path, output_dir: Path, name: str) -> Path:
    images = _images(source_dir)
    if not images:
        raise FileOperationError("El archivo ZIP no contiene imágenes compatibles.")
    output = output_dir / f"{_safe_name(name)}.pdf"
    try:
        output.write_bytes(img2pdf.convert([str(path) for path in images]))
    except (OSError, img2pdf.ImageOpenError) as exc:
        raise FileOperationError("No se pudieron unir las imágenes en un PDF.") from exc
    return output


def compress_images_zip(source_dir: Path, output_dir: Path, name: str) -> Path:
    images = _images(source_dir)
    if not images:
        raise FileOperationError("El archivo ZIP no contiene imágenes compatibles.")
    result_dir = output_dir / _safe_name(name)
    result_dir.mkdir()
    for source in images:
        relative = source.relative_to(source_dir)
        target = result_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            with Image.open(source, formats=INPUT_IMAGE_FORMATS) as image:
                if target.suffix.lower() in {".jpg", ".jpeg"}:
                    image.convert("RGB").save(target, optimize=True, quality=50)
                else:
                    image.save(target, optimize=True, quality=50)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise FileOperationError(f"No se pudo procesar {relative.name}.") from exc
    archive = output_dir / f"{result_dir.name}.zip"
    shutil.make_archive(str(archive.with_suffix("")), "zip", result_dir)
    return archive


def compress_folder_to_pdf(source_dir: Path, output_dir: Path, name: str) -> Path:
    images = _images(source_dir)
    if not images:
        raise FileOperationError("El archivo ZIP no contiene imágenes compatibles.")
    optimized = output_dir / "imagenes_optimizadas"
    optimized.mkdir()
    for index, source in enumerate(images, start=1):
        try:
            with Image.open(source, formats=INPUT_IMAGE_FORMATS) as image:
                image.convert("RGB").save(optimized / f"{index:04d}.jpg", "JPEG", optimize=True, quality=50)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise FileOperationError(f"No se pudo procesar {source.name}.") from exc
    return images_to_pdf(optimized, output_dir, name)


def _converter_command(source: Path, output: Path) -> list[str]:
    """LibreOffice si está instalado; si no, Microsoft Word a través de docx2pdf (Windows/macOS)."""
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office:
        return [office, "--headless", "--convert-to", "pdf", "--outdir", str(output.parent), str(source)]
    code = "import sys; from docx2pdf import convert; convert(sys.argv[1], sys.argv[2])"
    return [sys.executable, "-c", code, str(source), str(output)]


def word_to_pdf(source: Path, output_dir: Path, name: str, timeout: int = 120) -> Path:
    if source.suffix.lower() != ".docx":
        raise FileOperationError("Solo se aceptan documentos .docx.")
    if not zipfile.is_zipfile(source):  # un .docx real es un ZIP; se rechaza lo demás antes de abrirlo en Word
        raise FileOperationError("El archivo no es un documento .docx válido.")
    output = output_dir / f"{_safe_name(name)}.pdf"
    # El conversor corre en un proceso aparte: así el tiempo límite lo detiene de verdad.
    try:
        subprocess.run(
            _converter_command(source, output), check=True, capture_output=True, timeout=timeout, cwd=output_dir
        )
    except subprocess.TimeoutExpired as exc:
        raise FileOperationError("La conversión del documento tardó demasiado y se canceló.") from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        logger.warning("Falló la conversión de Word a PDF: %s", exc)
        raise FileOperationError(
            "No se pudo convertir el documento. En Windows instala Microsoft Word; en Linux instala LibreOffice."
        ) from exc
    produced = output_dir / f"{source.stem}.pdf"  # LibreOffice nombra el PDF como el original
    if not output.exists() and produced.exists():
        produced.replace(output)
    if not output.exists():
        raise FileOperationError("No se generó el PDF. Verifica que haya un conversor de Word instalado.")
    return output


def extract_zip_safely(
    archive: Path,
    destination: Path,
    max_entries: int = 10_000,
    max_uncompressed_bytes: int = 500 * 1024 * 1024,
) -> None:
    """Extrae un ZIP rechazando rutas que puedan escapar del directorio y tamaños desmedidos."""
    try:
        with zipfile.ZipFile(archive) as zipped:
            items = zipped.infolist()
            if len(items) > max_entries or sum(item.file_size for item in items) > max_uncompressed_bytes:
                raise FileOperationError("El ZIP excede los límites de extracción permitidos.")
            if any(item.flag_bits & 0x1 for item in items):
                raise FileOperationError("El ZIP tiene contraseña. Quítasela y vuelve a subirlo.")
            base = destination.resolve()
            for member in items:
                target = (destination / member.filename).resolve()
                if not target.is_relative_to(base):
                    raise FileOperationError("El ZIP contiene una ruta no permitida.")
            zipped.extractall(destination)
    # NotImplementedError: método de compresión que Python no conoce.
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError) as exc:
        raise FileOperationError("El archivo no es un ZIP válido.") from exc
