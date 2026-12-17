"""Una línea JSON por petición. Sin cuerpos, cabeceras, consultas ni datos personales."""

from collections.abc import Awaitable, Callable
import json
import logging
import time

from fastapi import FastAPI, Request, Response

from app.core.errors import REQUEST_ID_HEADER

logger = logging.getLogger("app.requests")


def register_request_logging(app: FastAPI) -> None:
    """Llamar después de `register_error_handling`, para que la respuesta ya lleve su request_id."""
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
        logger.propagate = False  # la línea ya es JSON: no pasa por el formato de texto

    @app.middleware("http")
    async def log_request(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        entry = {
            "request_id": response.headers.get(REQUEST_ID_HEADER),
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "ms": round((time.perf_counter() - start) * 1000, 1),
        }
        logger.info(json.dumps(entry))
        return response
