"""Forma única de error: {"detail": "texto", "request_id": "..."}.

Estándar de errores: todo error (incluidos 404, 422 y 500) responde igual, con `detail` en texto
y el mismo `request_id` en la cabecera `X-Request-ID` y en los logs.
"""

import logging
from collections.abc import Mapping
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"

# Textos por defecto de Starlette, que salen en inglés.
_DEFAULT_DETAILS = {
    "Not Found": "No se encontró el recurso solicitado.",
    "Method Not Allowed": "Método no permitido para esta ruta.",
}


def error_response(
    request: Request, status: int, detail: str, headers: Mapping[str, str] | None = None
) -> JSONResponse:
    body = {"detail": detail, "request_id": request.state.request_id}
    return JSONResponse(body, status_code=status, headers=headers)


def register_error_handling(app: FastAPI) -> None:
    """Llamar ANTES de agregar CORSMiddleware, para que los 500 salgan con cabeceras CORS."""

    @app.middleware("http")
    async def request_context(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        request.state.request_id = uuid4().hex[:12]
        try:
            response: Response = await call_next(request)
        except Exception:
            # El error original se registra una vez, aquí; el cliente solo recibe texto fijo.
            logger.exception(
                "Error no controlado %s %s [%s]", request.method, request.url.path, request.state.request_id
            )
            response = error_response(request, 500, "Error interno del servidor.")
        response.headers[REQUEST_ID_HEADER] = request.state.request_id
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail = _DEFAULT_DETAILS.get(str(exc.detail), str(exc.detail))
        return error_response(request, exc.status_code, detail, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Solo nombres de campo: nunca se devuelve el valor que mandó el usuario.
        fields = sorted({".".join(str(part) for part in error["loc"][1:]) or "cuerpo" for error in exc.errors()})
        return error_response(request, 422, f"Revisa estos datos: {', '.join(fields)}.")
