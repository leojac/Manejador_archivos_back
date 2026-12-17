"""Endpoints de salud: sin autenticación ni dependencias pesadas."""

import logging
import tempfile

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Salud"])


class HealthResponse(BaseModel):
    status: str


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """El proceso vive. No toca dependencias."""
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse)
def ready() -> HealthResponse:
    """Puede atender: hay dónde escribir los temporales, que es su única dependencia."""
    try:
        with tempfile.TemporaryFile(prefix="manejador-") as probe:
            probe.write(b"ok")
    except OSError as exc:
        logger.error("No se puede escribir en el directorio temporal: %s", exc)
        raise HTTPException(status_code=503, detail="Servicio no disponible.") from exc
    return HealthResponse(status="ready")
