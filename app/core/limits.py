"""Rechaza subidas demasiado grandes antes de recibir el cuerpo, no después de guardarlo en disco."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

from app.core.config import MB, get_settings
from app.core.errors import error_response

# Margen para las cabeceras y campos del multipart, además del archivo.
OVERHEAD = 64 * 1024


def register_body_limit(app: FastAPI) -> None:
    """Llamar antes de `register_error_handling`, que asigna el request_id."""

    @app.middleware("http")
    async def limit_body(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        if request.method in {"POST", "PUT", "PATCH"}:
            limit = get_settings().max_upload_bytes
            length = request.headers.get("content-length", "")
            if not length.isdigit():
                return error_response(request, 411, "Falta el tamaño de la petición.")
            if int(length) > limit + OVERHEAD:
                return error_response(request, 413, f"El archivo supera el límite de {limit // MB} MB.")
        return await call_next(request)
