"""Endpoint de salud: sin autenticación ni dependencias pesadas."""

from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["Salud"])


class HealthResponse(BaseModel):
    status: str


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")
