"""Punto de entrada de la API FastAPI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.files import router as files_router

app = FastAPI(title="Manejador de archivos", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(files_router, prefix="/api/v1")


@app.get("/health", tags=["Salud"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
