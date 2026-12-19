"""Contratos de entrada y salida de la API."""

from typing import Annotated

from fastapi import Form
from pydantic import BaseModel

OutputName = Annotated[str, Form(min_length=1, max_length=120, description="Nombre del archivo de salida")]
OutputExtension = Annotated[str, Form(min_length=1, max_length=10, description=".ico, .png, .jpg, .jpeg o .webp")]
StandardExtension = Annotated[str, Form(min_length=1, max_length=10, description=".jpg, .png o .webp")]
MaxSide = Annotated[
    int | None,
    Form(ge=16, le=10_000, description="Lado mayor máximo en píxeles; si se omite, se conserva el tamaño"),
]


class ErrorResponse(BaseModel):
    detail: str
    request_id: str
