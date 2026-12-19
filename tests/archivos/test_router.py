from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core import workspace as workspace_module
from app.main import create_app
from app.archivos import router as files_routes

API = "/api/v1/files"


def test_health_responde_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_compress_image_conserva_el_formato_png(client, png_bytes):
    response = client.post(
        f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")}, data={"name": "chica"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert "chica.png" in response.headers["content-disposition"]


def test_compress_image_rechaza_una_extension_no_permitida(client):
    response = client.post(f"{API}/compress-image", files={"file": ("virus.exe", b"x", "application/octet-stream")})

    assert response.status_code == 422
    assert response.json()["detail"] == "El tipo de archivo no está permitido."


def test_compress_image_rechaza_un_nombre_vacio(client, png_bytes):
    response = client.post(
        f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")}, data={"name": ""}
    )

    assert response.status_code == 422


def test_subida_que_supera_el_limite_responde_413(monkeypatch):
    monkeypatch.setenv("APP_MAX_UPLOAD_MB", "1")
    client = TestClient(create_app())

    response = client.post(
        f"{API}/compress-image", files={"file": ("grande.png", b"0" * (2 * 1024 * 1024), "image/png")}
    )

    assert response.status_code == 413
    assert "1 MB" in response.json()["detail"]


def test_convert_image_cambia_el_formato(client, png_bytes):
    response = client.post(
        f"{API}/convert-image",
        files={"file": ("foto.png", png_bytes, "image/png")},
        data={"name": "icono", "extension": ".ico"},
    )

    assert response.status_code == 200
    assert "icono.ico" in response.headers["content-disposition"]


def test_convert_image_con_extension_no_permitida_responde_422(client, png_bytes):
    response = client.post(
        f"{API}/convert-image",
        files={"file": ("foto.png", png_bytes, "image/png")},
        data={"name": "x", "extension": ".gif"},
    )

    assert response.status_code == 422
    assert "Formato no permitido" in response.json()["detail"]


@pytest.mark.parametrize("endpoint", ["images-to-pdf", "folder-to-pdf"])
def test_endpoints_zip_a_pdf_devuelven_un_pdf(client, zip_with_images, endpoint):
    response = client.post(
        f"{API}/{endpoint}", files={"file": ("fotos.zip", zip_with_images, "application/zip")}, data={"name": "doc"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_compress_folder_devuelve_un_zip(client, zip_with_images):
    response = client.post(f"{API}/compress-folder", files={"file": ("fotos.zip", zip_with_images, "application/zip")})

    assert response.status_code == 200
    assert response.content[:2] == b"PK"


def test_zip_invalido_responde_422(client):
    response = client.post(f"{API}/images-to-pdf", files={"file": ("roto.zip", b"no es zip", "application/zip")})

    assert response.status_code == 422
    assert "ZIP válido" in response.json()["detail"]


def test_zip_con_demasiados_archivos_responde_422(monkeypatch, zip_with_images):
    monkeypatch.setenv("APP_MAX_ZIP_ENTRIES", "1")
    client = TestClient(create_app())

    response = client.post(f"{API}/images-to-pdf", files={"file": ("fotos.zip", zip_with_images, "application/zip")})

    assert response.status_code == 422
    assert "límites" in response.json()["detail"]


def test_word_to_pdf_devuelve_el_pdf_generado(client, monkeypatch):
    def fake_word_to_pdf(source: Path, output_dir: Path, name: str, timeout: int) -> Path:
        output = output_dir / f"{name}.pdf"
        output.write_bytes(b"%PDF-falso")
        return output

    monkeypatch.setattr(files_routes.operations, "word_to_pdf", fake_word_to_pdf)

    response = client.post(
        f"{API}/word-to-pdf",
        files={"file": ("informe.docx", b"x", "application/octet-stream")},
        data={"name": "informe"},
    )

    assert response.status_code == 200
    assert response.content == b"%PDF-falso"


def test_word_to_pdf_rechaza_otra_extension(client):
    response = client.post(f"{API}/word-to-pdf", files={"file": ("informe.pdf", b"x", "application/pdf")})

    assert response.status_code == 422


def test_el_directorio_temporal_se_borra_cuando_la_peticion_falla(client, monkeypatch, tmp_path):
    temp_root = tmp_path / "ws"
    temp_root.mkdir()
    monkeypatch.setattr(workspace_module.tempfile, "mkdtemp", lambda prefix: str(temp_root))

    response = client.post(f"{API}/compress-image", files={"file": ("virus.exe", b"x", "application/octet-stream")})

    assert response.status_code == 422
    assert not temp_root.exists()


def test_el_directorio_temporal_se_borra_despues_de_enviar_el_archivo(client, monkeypatch, tmp_path, png_bytes):
    temp_root = tmp_path / "ws"
    temp_root.mkdir()
    monkeypatch.setattr(workspace_module.tempfile, "mkdtemp", lambda prefix: str(temp_root))

    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")})

    assert response.status_code == 200
    assert not temp_root.exists()


def test_un_error_inesperado_responde_500_sin_filtrar_detalles(monkeypatch, png_bytes):
    def explota(*args, **kwargs):
        raise RuntimeError("secreto-interno")

    monkeypatch.setattr(files_routes.operations, "compress_image", explota)
    client = TestClient(create_app(), raise_server_exceptions=False)

    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")})

    assert response.status_code == 500
    assert response.json() == {"detail": "Error interno del servidor.", "request_id": response.headers["x-request-id"]}
    assert "secreto-interno" not in response.text


def test_el_500_conserva_las_cabeceras_cors(monkeypatch, png_bytes):
    monkeypatch.setenv("APP_CORS_ORIGINS", "https://app.example.com")

    def explota(*args, **kwargs):
        raise RuntimeError("secreto-interno")

    monkeypatch.setattr(files_routes.operations, "compress_image", explota)
    client = TestClient(create_app(), raise_server_exceptions=False)

    response = client.post(
        f"{API}/compress-image",
        files={"file": ("foto.png", png_bytes, "image/png")},
        headers={"Origin": "https://app.example.com"},
    )

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "x-request-id" in response.headers["access-control-expose-headers"].lower()


def test_el_422_de_validacion_es_texto_y_no_devuelve_lo_enviado(client, png_bytes):
    response = client.post(
        f"{API}/convert-image", files={"file": ("foto.png", png_bytes, "image/png")}, data={"extension": "secreto"}
    )

    assert response.status_code == 422
    body = response.json()
    assert body["detail"] == "Revisa estos datos: name."
    assert set(body) == {"detail", "request_id"}
    assert body["request_id"] == response.headers["x-request-id"]


def test_los_errores_http_usan_la_misma_forma(client):
    for method, path, status in [("get", "/no-existe", 404), ("get", f"{API}/compress-image", 405)]:
        response = getattr(client, method)(path)
        assert response.status_code == status
        assert set(response.json()) == {"detail", "request_id"}
        assert response.json()["detail"] not in {"Not Found", "Method Not Allowed"}


def test_en_produccion_no_se_publica_la_documentacion(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    client = TestClient(create_app())

    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/health").status_code == 200


def test_una_bomba_de_descompresion_responde_422(monkeypatch, png_bytes):
    from PIL import Image

    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10)
    client = TestClient(create_app(), raise_server_exceptions=False)

    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")})

    assert response.status_code == 422


def test_un_docx_falso_se_rechaza_antes_de_convertir(client):
    response = client.post(
        f"{API}/word-to-pdf", files={"file": ("falso.docx", b"no soy un zip", "application/octet-stream")}
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "El archivo no es un documento .docx válido."


def test_una_operacion_lenta_responde_504(monkeypatch, png_bytes):
    import time

    monkeypatch.setenv("APP_OPERATION_TIMEOUT_SECONDS", "1")

    def lenta(*args, **kwargs):
        time.sleep(1.5)

    monkeypatch.setattr(files_routes.operations, "compress_image", lenta)
    client = TestClient(create_app())

    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")})

    assert response.status_code == 504


def test_cors_permite_solo_los_origenes_configurados(monkeypatch):
    monkeypatch.setenv("APP_CORS_ORIGINS", "https://app.example.com")
    client = TestClient(create_app())

    permitido = client.get("/health", headers={"Origin": "https://app.example.com"})
    ajeno = client.get("/health", headers={"Origin": "https://otro.com"})

    assert permitido.headers["access-control-allow-origin"] == "https://app.example.com"
    assert "access-control-allow-origin" not in ajeno.headers


def test_convert_image_acepta_webp_por_http(client, png_bytes):
    response = client.post(
        f"{API}/convert-image",
        files={"file": ("foto.png", png_bytes, "image/png")},
        data={"name": "salida", "extension": ".webp"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/webp"
    assert "salida.webp" in response.headers["content-disposition"]


def _folder(png_bytes: bytes) -> list[tuple[str, tuple[str, bytes, str]]]:
    return [
        ("files", ("vacaciones/a.png", png_bytes, "image/png")),
        ("files", ("vacaciones/playa/b.png", png_bytes, "image/png")),
    ]


@pytest.mark.parametrize("endpoint", ["images-to-pdf", "folder-to-pdf"])
def test_endpoints_a_pdf_aceptan_una_carpeta(client, png_bytes, endpoint):
    response = client.post(f"{API}/{endpoint}", files=_folder(png_bytes), data={"name": "doc"})

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")


def test_compress_folder_acepta_una_carpeta_y_conserva_subcarpetas(client, png_bytes):
    import io
    import zipfile

    response = client.post(f"{API}/compress-folder", files=_folder(png_bytes), data={"max_side": "32"})

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "vacaciones/playa/b.png" in archive.namelist()


def test_standardize_folder_devuelve_un_zip_con_el_formato_elegido(client, png_bytes):
    import io
    import zipfile

    response = client.post(f"{API}/standardize-folder", files=_folder(png_bytes), data={"extension": ".webp"})

    assert response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "vacaciones/a.webp" in archive.namelist()


def test_standardize_folder_acepta_un_zip(client, zip_with_images):
    response = client.post(
        f"{API}/standardize-folder",
        files={"file": ("fotos.zip", zip_with_images, "application/zip")},
        data={"extension": ".jpg"},
    )

    assert response.status_code == 200
    assert response.content[:2] == b"PK"


def test_una_operacion_de_carpeta_sin_archivos_responde_422(client):
    response = client.post(f"{API}/standardize-folder", data={"extension": ".jpg"})

    assert response.status_code == 422
    assert "carpeta" in response.json()["detail"]


@pytest.mark.parametrize("filename", ["../fuera.png", "C:/fuera.png", "a/../../fuera.png"])
def test_una_carpeta_no_puede_escribir_fuera_del_directorio(client, png_bytes, filename):
    response = client.post(f"{API}/compress-folder", files=[("files", (filename, png_bytes, "image/png"))])

    assert response.status_code in {200, 422}
    if response.status_code == 200:  # se descartan `..` y la ruta queda dentro
        import io
        import zipfile

        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            assert all(".." not in name for name in archive.namelist())


def test_una_carpeta_con_archivos_que_no_son_imagen_responde_422(client):
    response = client.post(f"{API}/compress-folder", files=[("files", ("notas.txt", b"hola", "text/plain"))])

    assert response.status_code == 422


def test_compress_image_con_tamano_maximo_fuera_de_rango_responde_422(client, png_bytes):
    response = client.post(
        f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")}, data={"max_side": "5"}
    )

    assert response.status_code == 422
