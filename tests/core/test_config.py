from pydantic import ValidationError
import pytest

from app.core.config import MB, Settings


def test_valores_por_defecto():
    settings = Settings()

    assert settings.env == "development"
    assert settings.cors_origins == (
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8084",
        "http://127.0.0.1:8084",
    )
    assert settings.max_upload_bytes == 100 * MB
    assert settings.max_zip_uncompressed_bytes == 500 * MB
    assert settings.port == 8000
    assert not settings.is_production


def test_lee_variables_y_separa_origenes_por_comas(monkeypatch):
    monkeypatch.setenv("APP_CORS_ORIGINS", " https://a.com , https://b.com ")
    monkeypatch.setenv("APP_MAX_UPLOAD_MB", "5")
    monkeypatch.setenv("APP_PORT", "9000")
    monkeypatch.setenv("APP_LOG_LEVEL", "debug")

    settings = Settings()

    assert settings.cors_origins == ("https://a.com", "https://b.com")
    assert settings.max_upload_bytes == 5 * MB
    assert settings.port == 9000
    assert settings.log_level == "DEBUG"


def test_una_variable_vacia_usa_el_valor_por_defecto(monkeypatch):
    monkeypatch.setenv("APP_PORT", "")

    assert Settings().port == 8000


def test_lee_el_archivo_env(monkeypatch, tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("APP_PORT=9100\nINSTALL_LIBREOFFICE=false\n", encoding="utf-8")
    monkeypatch.setitem(Settings.model_config, "env_file", env_file)

    assert Settings().port == 9100


@pytest.mark.parametrize("origins", ["*", "https://a.com,*", ","])
def test_produccion_rechaza_cors_global_o_vacio(monkeypatch, origins):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("APP_CORS_ORIGINS", origins)

    with pytest.raises(ValidationError, match="orígenes explícitos"):
        Settings()


def test_produccion_acepta_origenes_explicitos(monkeypatch):
    monkeypatch.setenv("APP_ENV", "Production")
    monkeypatch.setenv("APP_CORS_ORIGINS", "https://app.example.com")

    assert Settings().is_production


@pytest.mark.parametrize(
    ("name", "value"),
    [("APP_PORT", "abc"), ("APP_MAX_UPLOAD_MB", "0"), ("APP_LOG_LEVEL", "VERBOSE"), ("APP_ENV", "produccion")],
)
def test_un_valor_invalido_impide_arrancar_e_indica_el_campo(monkeypatch, name, value):
    monkeypatch.setenv(name, value)

    with pytest.raises(ValidationError, match=name.removeprefix("APP_").lower()):
        Settings()
