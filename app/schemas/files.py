"""Contratos de entrada y salida de la API."""

from typing import Annotated

from fastapi import Form
from pydantic import BaseModel

OutputName = Annotated[str, Form(min_length=1, max_length=120, description="Nombre del archivo de salida")]
OutputExtension = Annotated[str, Form(min_length=1, max_length=10, description=".ico, .png, .jpg o .jpeg")]


class HealthResponse(BaseModel):
    status: str


class ErrorResponse(BaseModel):
    detail: str
