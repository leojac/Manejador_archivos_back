"""Configuración de la aplicación: única fuente de variables de entorno.

Ningún otro módulo debe leer `os.environ` directamente; todo pasa por `get_settings()`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
import os

MB = 1024 * 1024
LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
# El front de manejador_archivos en local (DEV_PORT 5174) y en Docker (APP_PORT 8084).
DEFAULT_CORS_ORIGINS = "http://localhost:5174,http://127.0.0.1:5174,http://localhost:8084,http://127.0.0.1:8084"


@dataclass(frozen=True)
class Settings:
    environment: str
    cors_origins: tuple[str, ...]
    max_upload_bytes: int
    max_zip_entries: int
    max_zip_uncompressed_bytes: int
    operation_timeout_seconds: int
    max_concurrent_operations: int
    log_level: str
    host: str
    port: int

    @property
    def is_production(self) -> bool:
        return self.environment == "production"


def _int(env: Mapping[str, str], name: str, default: int, minimum: int = 1) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} debe ser un número entero.") from exc
    if value < minimum:
        raise ValueError(f"{name} debe ser {minimum} o mayor.")
    return value


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Construye la configuración y falla al arrancar si es insegura o inválida."""
    source = os.environ if env is None else env
    origins = tuple(
        item.strip()
        for item in source.get("APP_CORS_ORIGINS", DEFAULT_CORS_ORIGINS).split(",")
        if item.strip()
    )
    settings = Settings(
        environment=source.get("APP_ENV", "development").strip().lower() or "development",
        cors_origins=origins,
        max_upload_bytes=_int(source, "APP_MAX_UPLOAD_MB", 100) * MB,
        max_zip_entries=_int(source, "APP_MAX_ZIP_ENTRIES", 10_000),
        max_zip_uncompressed_bytes=_int(source, "APP_MAX_ZIP_UNCOMPRESSED_MB", 500) * MB,
        operation_timeout_seconds=_int(source, "APP_OPERATION_TIMEOUT_SECONDS", 120),
        max_concurrent_operations=_int(source, "APP_MAX_CONCURRENT_OPERATIONS", 2),
        log_level=source.get("APP_LOG_LEVEL", "INFO").strip().upper() or "INFO",
        host=source.get("APP_HOST", "127.0.0.1").strip() or "127.0.0.1",
        port=_int(source, "APP_PORT", 8000),
    )
    if settings.log_level not in LOG_LEVELS:
        raise ValueError("APP_LOG_LEVEL debe ser DEBUG, INFO, WARNING, ERROR o CRITICAL.")
    if settings.is_production and ("*" in settings.cors_origins or not settings.cors_origins):
        raise ValueError("En producción APP_CORS_ORIGINS debe listar orígenes explícitos, nunca '*'.")
    return settings


@lru_cache
def get_settings() -> Settings:
    return load_settings()
