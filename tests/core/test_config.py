import pytest

from app.core.config import MB, load_settings


def test_valores_por_defecto():
    settings = load_settings({})

    assert settings.environment == "development"
    assert settings.cors_origins == (
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8084",
        "http://127.0.0.1:8084",
    )
    assert settings.max_upload_bytes == 100 * MB
    assert settings.port == 8000
    assert not settings.is_production


def test_lee_variables_y_separa_origenes_por_comas():
    settings = load_settings(
        {"APP_CORS_ORIGINS": " https://a.com , https://b.com ", "APP_MAX_UPLOAD_MB": "5", "APP_PORT": "9000"}
    )

    assert settings.cors_origins == ("https://a.com", "https://b.com")
    assert settings.max_upload_bytes == 5 * MB
    assert settings.port == 9000


def test_produccion_rechaza_cors_global():
    with pytest.raises(ValueError, match="orígenes explícitos"):
        load_settings({"APP_ENV": "production", "APP_CORS_ORIGINS": "*"})


def test_produccion_acepta_origenes_explicitos():
    settings = load_settings({"APP_ENV": "Production", "APP_CORS_ORIGINS": "https://app.example.com"})

    assert settings.is_production


def test_entero_invalido_indica_la_variable():
    with pytest.raises(ValueError, match="APP_PORT"):
        load_settings({"APP_PORT": "abc"})


def test_entero_menor_al_minimo_falla():
    with pytest.raises(ValueError, match="APP_MAX_UPLOAD_MB"):
        load_settings({"APP_MAX_UPLOAD_MB": "0"})


def test_nivel_de_log_invalido_falla():
    with pytest.raises(ValueError, match="APP_LOG_LEVEL"):
        load_settings({"APP_LOG_LEVEL": "VERBOSE"})
