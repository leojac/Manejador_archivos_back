from pathlib import Path
import sys
import types
import zipfile

import pytest

from app.services import file_operations as operations


def _write_images(directory: Path, png_bytes: bytes, names: tuple[str, ...] = ("a.png", "sub/b.png")) -> None:
    for name in names:
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(png_bytes)


def test_compress_image_genera_jpg_con_el_nombre_pedido(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    result = operations.compress_image(source, tmp_path, "salida")

    assert result == tmp_path / "salida.jpg"
    assert result.read_bytes()[:3] == b"\xff\xd8\xff"


def test_compress_image_rechaza_un_archivo_que_no_es_imagen(tmp_path):
    source = tmp_path / "falso.png"
    source.write_text("no soy una imagen")

    with pytest.raises(operations.FileOperationError, match="imagen válida"):
        operations.compress_image(source, tmp_path, "salida")


def test_el_nombre_de_salida_no_puede_salirse_del_directorio(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    result = operations.compress_image(source, tmp_path, "../../escape")

    assert result.parent == tmp_path
    assert result.name == "escape.jpg"


def test_nombre_de_salida_vacio_falla(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    with pytest.raises(operations.FileOperationError, match="nombre de salida"):
        operations.compress_image(source, tmp_path, "   ")


@pytest.mark.parametrize("extension", [".png", ".jpg", ".jpeg", ".ico", ".PNG"])
def test_convert_image_acepta_los_formatos_permitidos(tmp_path, png_bytes, extension):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    result = operations.convert_image(source, tmp_path, "nuevo", extension)

    assert result.suffix == extension.lower()
    assert result.stat().st_size > 0


def test_convert_image_rechaza_formatos_no_permitidos(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    with pytest.raises(operations.FileOperationError, match="Formato no permitido"):
        operations.convert_image(source, tmp_path, "nuevo", ".gif")


def test_convert_image_rechaza_un_archivo_corrupto(tmp_path):
    source = tmp_path / "roto.png"
    source.write_bytes(b"basura")

    with pytest.raises(operations.FileOperationError, match="No se pudo convertir"):
        operations.convert_image(source, tmp_path, "nuevo", ".png")


def test_images_to_pdf_une_las_imagenes_en_un_pdf(tmp_path, png_bytes):
    source_dir = tmp_path / "in"
    _write_images(source_dir, png_bytes)

    result = operations.images_to_pdf(source_dir, tmp_path, "unido")

    assert result.name == "unido.pdf"
    assert result.read_bytes().startswith(b"%PDF")


def test_images_to_pdf_sin_imagenes_falla(tmp_path):
    source_dir = tmp_path / "in"
    source_dir.mkdir()
    (source_dir / "notas.txt").write_text("hola")

    with pytest.raises(operations.FileOperationError, match="no contiene imágenes"):
        operations.images_to_pdf(source_dir, tmp_path, "unido")


def test_compress_images_zip_conserva_la_estructura_de_carpetas(tmp_path, png_bytes):
    source_dir = tmp_path / "in"
    _write_images(source_dir, png_bytes)
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    result = operations.compress_images_zip(source_dir, output_dir, "comprimidas")

    with zipfile.ZipFile(result) as archive:
        assert sorted(archive.namelist()) == ["a.png", "sub/", "sub/b.png"]


def test_compress_images_zip_sin_imagenes_falla(tmp_path):
    source_dir = tmp_path / "in"
    source_dir.mkdir()

    with pytest.raises(operations.FileOperationError, match="no contiene imágenes"):
        operations.compress_images_zip(source_dir, tmp_path, "comprimidas")


def test_compress_folder_to_pdf_genera_un_pdf(tmp_path, png_bytes):
    source_dir = tmp_path / "in"
    _write_images(source_dir, png_bytes)
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    result = operations.compress_folder_to_pdf(source_dir, output_dir, "optimizado")

    assert result.read_bytes().startswith(b"%PDF")


def test_word_to_pdf_rechaza_otra_extension(tmp_path):
    source = tmp_path / "doc.txt"
    source.write_text("hola")

    with pytest.raises(operations.FileOperationError, match=".docx"):
        operations.word_to_pdf(source, tmp_path, "salida")


def test_word_to_pdf_usa_el_conversor_instalado(tmp_path, monkeypatch):
    def fake_convert(source: str, output: str) -> None:
        Path(output).write_bytes(b"%PDF-falso")

    monkeypatch.setitem(sys.modules, "docx2pdf", types.SimpleNamespace(convert=fake_convert))
    source = tmp_path / "doc.docx"
    source.write_bytes(b"x")

    result = operations.word_to_pdf(source, tmp_path, "salida")

    assert result == tmp_path / "salida.pdf"


def test_word_to_pdf_traduce_el_fallo_del_conversor(tmp_path, monkeypatch):
    def broken_convert(source: str, output: str) -> None:
        raise RuntimeError("Word no está instalado")

    monkeypatch.setitem(sys.modules, "docx2pdf", types.SimpleNamespace(convert=broken_convert))
    source = tmp_path / "doc.docx"
    source.write_bytes(b"x")

    with pytest.raises(operations.FileOperationError, match="Microsoft Word"):
        operations.word_to_pdf(source, tmp_path, "salida")


def test_word_to_pdf_falla_si_no_se_genero_el_pdf(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docx2pdf", types.SimpleNamespace(convert=lambda source, output: None))
    source = tmp_path / "doc.docx"
    source.write_bytes(b"x")

    with pytest.raises(operations.FileOperationError, match="No se generó el PDF"):
        operations.word_to_pdf(source, tmp_path, "salida")


def test_extract_zip_safely_extrae_un_zip_valido(tmp_path):
    archive = tmp_path / "ok.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("carpeta/a.txt", "hola")
    destination = tmp_path / "out"
    destination.mkdir()

    operations.extract_zip_safely(archive, destination)

    assert (destination / "carpeta" / "a.txt").read_text() == "hola"


def test_extract_zip_safely_rechaza_rutas_que_escapan(tmp_path):
    archive = tmp_path / "malo.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("../escape.txt", "x")
    destination = tmp_path / "out"
    destination.mkdir()

    with pytest.raises(operations.FileOperationError, match="ruta no permitida"):
        operations.extract_zip_safely(archive, destination)

    assert not (tmp_path / "escape.txt").exists()


def test_extract_zip_safely_rechaza_demasiados_archivos(tmp_path):
    archive = tmp_path / "muchos.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        for index in range(3):
            zipped.writestr(f"{index}.txt", "x")
    destination = tmp_path / "out"
    destination.mkdir()

    with pytest.raises(operations.FileOperationError, match="límites"):
        operations.extract_zip_safely(archive, destination, max_entries=2)


def test_extract_zip_safely_rechaza_tamano_descomprimido_excesivo(tmp_path):
    archive = tmp_path / "pesado.zip"
    with zipfile.ZipFile(archive, "w") as zipped:
        zipped.writestr("grande.txt", "a" * 2048)
    destination = tmp_path / "out"
    destination.mkdir()

    with pytest.raises(operations.FileOperationError, match="límites"):
        operations.extract_zip_safely(archive, destination, max_uncompressed_bytes=1024)


def test_extract_zip_safely_rechaza_un_archivo_que_no_es_zip(tmp_path):
    archive = tmp_path / "falso.zip"
    archive.write_text("no soy un zip")
    destination = tmp_path / "out"
    destination.mkdir()

    with pytest.raises(operations.FileOperationError, match="ZIP válido"):
        operations.extract_zip_safely(archive, destination)
