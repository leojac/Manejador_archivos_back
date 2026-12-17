"""Salud, logs y límite de cuerpo."""

import io
import json
import logging
import tempfile
import zipfile

from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app

API = "/api/v1/files"


def test_ready_responde_si_puede_escribir_temporales(client):
    assert client.get("/ready").json() == {"status": "ready"}


def test_ready_responde_503_si_no_puede_escribir(client, monkeypatch):
    def sin_espacio(*args, **kwargs):
        raise OSError("disco lleno en /ruta/interna")

    monkeypatch.setattr(tempfile, "TemporaryFile", sin_espacio)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Servicio no disponible."


def test_cada_peticion_deja_una_linea_json_sin_la_consulta(client, caplog):
    logger = logging.getLogger("app.requests")
    logger.addHandler(caplog.handler)
    try:
        response = client.get("/health?correo=ana@example.com")
    finally:
        logger.removeHandler(caplog.handler)

    line = next(record.getMessage() for record in caplog.records if record.name == logger.name)
    entry = json.loads(line)
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert (entry["method"], entry["path"], entry["status"]) == ("GET", "/health", 200)
    assert "ana@example.com" not in line


def test_un_cuerpo_enorme_se_rechaza_antes_de_recibirlo(monkeypatch):
    monkeypatch.setenv("APP_MAX_UPLOAD_MB", "1")
    client = TestClient(create_app())

    response = client.post(f"{API}/compress-image", content=b"x", headers={"Content-Length": str(50 * 1024 * 1024)})

    assert response.status_code == 413
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_sin_content_length_responde_411(client):
    response = client.post(f"{API}/compress-image", content=iter([b"x"]))

    assert response.status_code == 411


def test_un_zip_con_contrasena_responde_422(client, zip_with_images):
    # Marca como cifradas la cabecera local y la del directorio central de cada entrada.
    data = bytearray(zip_with_images)
    with zipfile.ZipFile(io.BytesIO(zip_with_images)) as archive:
        for item in archive.infolist():
            data[item.header_offset + 6] |= 1
    start = 0
    while (start := data.find(b"PK\x01\x02", start)) != -1:
        data[start + 8] |= 1
        start += 4

    response = client.post(f"{API}/images-to-pdf", files={"file": ("fotos.zip", bytes(data), "application/zip")})

    assert response.status_code == 422
    assert "contraseña" in response.json()["detail"]


def test_el_tipo_lo_decide_el_contenido_y_no_la_extension(client):
    buffer = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buffer, "GIF")

    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", buffer.getvalue(), "image/png")})

    assert response.status_code == 422


def test_la_descarga_no_se_guarda_en_cache_ni_se_interpreta(client, png_bytes):
    response = client.post(f"{API}/compress-image", files={"file": ("foto.png", png_bytes, "image/png")})

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"
