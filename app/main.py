"""Punto de entrada de la API FastAPI."""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.archivos.router import router as files_router
from app.core.config import get_settings
from app.core.errors import REQUEST_ID_HEADER, register_error_handling
from app.core.health import router as health_router


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    # En producción no se publica la documentación interactiva ni el esquema OpenAPI.
    application = FastAPI(
        title="Manejador de archivos",
        version="1.0.0",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )
    register_error_handling(application)  # antes de CORS: así los 500 también llevan sus cabeceras
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["Content-Disposition", REQUEST_ID_HEADER],
    )
    application.include_router(files_router, prefix="/api/v1")

    application.include_router(health_router)

    return application


app = create_app()
