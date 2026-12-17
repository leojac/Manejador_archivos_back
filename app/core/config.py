"""Configuración de la aplicación: única fuente de variables de entorno.

Ningún otro módulo debe leer `os.environ` directamente; todo pasa por `get_settings()`.
Si un valor es inválido o inseguro, la app no arranca.
"""

from functools import lru_cache
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

MB = 1024 * 1024
# El front de manejador_archivos en local (DEV_PORT 5174) y en Docker (APP_PORT 8084).
DEFAULT_CORS_ORIGINS = (
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:8084",
    "http://127.0.0.1:8084",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="APP_", env_file=".env", env_ignore_empty=True, extra="ignore")

    env: Literal["development", "production"] = "development"
    cors_origins: Annotated[tuple[str, ...], NoDecode] = DEFAULT_CORS_ORIGINS
    max_upload_mb: int = Field(default=100, ge=1)
    max_zip_entries: int = Field(default=10_000, ge=1)
    max_zip_uncompressed_mb: int = Field(default=500, ge=1)
    operation_timeout_seconds: int = Field(default=120, ge=1)
    max_concurrent_operations: int = Field(default=2, ge=1)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    @field_validator("env", mode="before")
    @classmethod
    def _lower(cls, value: object) -> object:
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper(cls, value: object) -> object:
        return value.strip().upper() if isinstance(value, str) else value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(item.strip() for item in value.split(",") if item.strip())
        return value

    @model_validator(mode="after")
    def _explicit_origins_in_production(self) -> Self:
        if self.is_production and ("*" in self.cors_origins or not self.cors_origins):
            raise ValueError("En producción APP_CORS_ORIGINS debe listar orígenes explícitos, nunca '*'.")
        return self

    @property
    def is_production(self) -> bool:
        return self.env == "production"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * MB

    @property
    def max_zip_uncompressed_bytes(self) -> int:
        return self.max_zip_uncompressed_mb * MB


@lru_cache
def get_settings() -> Settings:
    return Settings()
