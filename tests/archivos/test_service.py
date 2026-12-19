from pathlib import Path
import sys
import zipfile

from PIL import Image
import pytest

from app.archivos import service as operations


def _write_images(directory: Path, png_bytes: bytes, names: tuple[str, ...] = ("a.png", "sub/b.png")) -> None:
    for name in names:
        target = directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(png_bytes)


def _write_docx(path):
    """Un .docx mínimo: lo que importa para la validación es que sea un ZIP."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")


def test_compress_image_genera_jpg_con_el_nombre_pedido(tmp_path):
    source = tmp_path / "origen.jpg"
    _photo(source, "JPEG")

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
    assert result.name == "escape.png"


def test_nombre_de_salida_vacio_falla(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    with pytest.raises(operations.FileOperationError, match="nombre de salida"):
        operations.compress_image(source, tmp_path, "   ")


@pytest.mark.parametrize("extension", [".png", ".jpg", ".jpeg", ".webp", ".ico", ".PNG", ".WEBP"])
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


def _fake_converter(monkeypatch, script: str) -> None:
    """Sustituye el conversor real por un programa pequeño de Python que recibe (origen, destino)."""
    monkeypatch.setattr(
        operations,
        "_converter_command",
        lambda source, output: [sys.executable, "-c", script, str(source), str(output)],
    )


def test_word_to_pdf_usa_el_conversor_instalado(tmp_path, monkeypatch):
    _fake_converter(monkeypatch, "import sys; open(sys.argv[2], 'wb').write(b'%PDF-falso')")
    source = tmp_path / "doc.docx"
    _write_docx(source)

    result = operations.word_to_pdf(source, tmp_path, "salida")

    assert result == tmp_path / "salida.pdf"
    assert result.read_bytes() == b"%PDF-falso"


def test_word_to_pdf_renombra_el_pdf_que_deja_libreoffice(tmp_path, monkeypatch):
    _fake_converter(
        monkeypatch, "import sys, pathlib; p = pathlib.Path(sys.argv[1]); p.with_suffix('.pdf').write_bytes(b'%PDF')"
    )
    source = tmp_path / "doc.docx"
    _write_docx(source)

    result = operations.word_to_pdf(source, tmp_path, "salida")

    assert result == tmp_path / "salida.pdf"


def test_word_to_pdf_traduce_el_fallo_del_conversor(tmp_path, monkeypatch):
    _fake_converter(monkeypatch, "raise SystemExit(1)")
    source = tmp_path / "doc.docx"
    _write_docx(source)

    with pytest.raises(operations.FileOperationError, match="Microsoft Word"):
        operations.word_to_pdf(source, tmp_path, "salida")


def test_word_to_pdf_falla_si_no_se_genero_el_pdf(tmp_path, monkeypatch):
    _fake_converter(monkeypatch, "pass")
    source = tmp_path / "doc.docx"
    _write_docx(source)

    with pytest.raises(operations.FileOperationError, match="No se generó el PDF"):
        operations.word_to_pdf(source, tmp_path, "salida")


def test_word_to_pdf_corta_el_conversor_que_se_cuelga(tmp_path, monkeypatch):
    _fake_converter(monkeypatch, "import time; time.sleep(30)")
    source = tmp_path / "doc.docx"
    _write_docx(source)

    with pytest.raises(operations.FileOperationError, match="tardó demasiado"):
        operations.word_to_pdf(source, tmp_path, "salida", timeout=1)


def test_el_comando_del_conversor_prefiere_libreoffice(tmp_path, monkeypatch):
    monkeypatch.setattr(operations.shutil, "which", lambda name: "/usr/bin/soffice" if name == "soffice" else None)

    command = operations._converter_command(tmp_path / "a.docx", tmp_path / "b.pdf")

    assert command[:2] == ["/usr/bin/soffice", "--headless"]


def test_el_comando_del_conversor_usa_word_si_no_hay_libreoffice(tmp_path, monkeypatch):
    monkeypatch.setattr(operations.shutil, "which", lambda name: None)

    command = operations._converter_command(tmp_path / "a.docx", tmp_path / "b.pdf")

    assert command[0] == sys.executable
    assert "docx2pdf" in command[2]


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


def _transparent_png(path):
    Image.new("RGBA", (8, 8), (200, 30, 30, 0)).save(path, "PNG")


@pytest.mark.parametrize("extension", [".webp", ".png"])
def test_convert_image_conserva_la_transparencia_en_webp_y_png(tmp_path, extension):
    source = tmp_path / "transparente.png"
    _transparent_png(source)

    result = operations.convert_image(source, tmp_path, "nuevo", extension)

    with Image.open(result) as converted:
        assert converted.mode == "RGBA"
        assert converted.getpixel((0, 0))[3] == 0


def test_convert_image_a_jpg_rellena_la_transparencia(tmp_path):
    source = tmp_path / "transparente.png"
    _transparent_png(source)

    result = operations.convert_image(source, tmp_path, "nuevo", ".jpg")

    with Image.open(result) as converted:
        assert converted.mode == "RGB"


def test_convert_image_genera_un_webp_valido(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    result = operations.convert_image(source, tmp_path, "nuevo", ".webp")

    assert result.read_bytes()[:4] == b"RIFF" and result.read_bytes()[8:12] == b"WEBP"


def _photo(path: Path, fmt: str, size: tuple[int, int] = (400, 300), mode: str = "RGB") -> None:
    """Imagen con ruido: a diferencia de un color plano, se comprime como una foto real."""
    noise = Image.effect_noise(size, 60).convert(mode)
    noise.save(path, fmt)


@pytest.mark.parametrize(
    ("name", "fmt", "expected"),
    [
        ("a.png", "PNG", ".png"),
        ("a.webp", "WEBP", ".webp"),
        ("a.jpeg", "JPEG", ".jpeg"),
        ("a.bmp", "BMP", ".jpg"),
        ("a.tif", "TIFF", ".jpg"),
    ],
)
def test_compress_image_conserva_el_formato_web_y_pasa_bmp_y_tiff_a_jpg(tmp_path, name, fmt, expected):
    source = tmp_path / name
    _photo(source, fmt)

    result = operations.compress_image(source, tmp_path, "salida")

    assert result.suffix == expected
    assert result.stat().st_size <= source.stat().st_size


def test_compress_image_conserva_la_transparencia_de_un_png(tmp_path):
    source = tmp_path / "logo.png"
    _transparent_png(source)

    result = operations.compress_image(source, tmp_path, "salida")

    with Image.open(result) as optimized:
        assert optimized.convert("RGBA").getpixel((0, 0))[3] == 0


def test_compress_image_reduce_al_tamano_maximo(tmp_path):
    source = tmp_path / "grande.jpg"
    _photo(source, "JPEG", size=(800, 400))

    result = operations.compress_image(source, tmp_path, "salida", max_side=200)

    with Image.open(result) as optimized:
        assert optimized.size == (200, 100)


def test_compress_image_si_no_gana_nada_deja_el_original(tmp_path):
    source = tmp_path / "ya_optimizada.jpg"
    _photo(source, "JPEG")
    Image.open(source).save(source, "JPEG", quality=10)  # ya muy comprimida: re-codificarla pesaría más

    result = operations.compress_image(source, tmp_path, "salida")

    assert result.read_bytes() == source.read_bytes()


def test_compress_image_rechaza_un_tamano_maximo_absurdo(tmp_path, png_bytes):
    source = tmp_path / "origen.png"
    source.write_bytes(png_bytes)

    with pytest.raises(operations.FileOperationError, match="tamaño máximo"):
        operations.compress_image(source, tmp_path, "salida", max_side=1)


def test_compress_images_zip_pasa_bmp_a_jpg_sin_pisar_nombres(tmp_path):
    source_dir = tmp_path / "in"
    source_dir.mkdir()
    _photo(source_dir / "foto.bmp", "BMP")
    _photo(source_dir / "foto.jpg", "JPEG")
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    result = operations.compress_images_zip(source_dir, output_dir, "optimizadas")

    with zipfile.ZipFile(result) as archive:
        assert sorted(archive.namelist()) == ["foto-2.jpg", "foto.jpg"]


def test_standardize_folder_deja_todo_en_el_formato_elegido(tmp_path):
    source_dir = tmp_path / "in"
    (source_dir / "sub").mkdir(parents=True)
    _photo(source_dir / "a.png", "PNG")
    _photo(source_dir / "sub" / "b.bmp", "BMP")
    _photo(source_dir / "c.webp", "WEBP")
    _photo(source_dir / "d.jpeg", "JPEG")
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    result = operations.standardize_folder(source_dir, output_dir, "jpgs", ".jpg")

    with zipfile.ZipFile(result) as archive:
        files = sorted(name for name in archive.namelist() if not name.endswith("/"))
        assert files == ["a.jpg", "c.jpg", "d.jpg", "sub/b.jpg"]
        for name in files:
            assert archive.read(name)[:3] == b"\xff\xd8\xff"
        assert archive.read("d.jpg") == (source_dir / "d.jpeg").read_bytes()  # ya era JPG: se copia tal cual


def test_standardize_folder_a_jpg_pone_fondo_blanco_a_lo_transparente(tmp_path):
    source_dir = tmp_path / "in"
    source_dir.mkdir()
    _transparent_png(source_dir / "logo.png")
    output_dir = tmp_path / "out"
    output_dir.mkdir()

    result = operations.standardize_folder(source_dir, output_dir, "jpgs", ".jpg")

    with zipfile.ZipFile(result) as archive, Image.open(archive.open("logo.jpg")) as converted:
        assert all(channel > 245 for channel in converted.getpixel((0, 0)))


def test_standardize_folder_rechaza_formatos_no_estandar(tmp_path, png_bytes):
    source_dir = tmp_path / "in"
    _write_images(source_dir, png_bytes)

    with pytest.raises(operations.FileOperationError, match="Formato no permitido"):
        operations.standardize_folder(source_dir, tmp_path, "x", ".ico")
