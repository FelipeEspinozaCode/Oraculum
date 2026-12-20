from typing import Annotated

from fastapi import HTTPException
from pydantic import Field

from oraculum import InterpretationDepth, UnsupportedOracleDomainError

Depth = Annotated[
    int,
    Field(ge=1, le=3, description="Profundidad: 1=Básico, 2=Intermedio, 3=Profundo"),
]


def depth_enum(value: int) -> InterpretationDepth:
    try:
        return InterpretationDepth(value)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail="Profundidad inválida. Usa 1 (básico), 2 (intermedio) o 3 (profundo).",
        ) from exc


def handle_service_error(domain: str, exc: Exception) -> HTTPException:
    """Convierte errores internos en respuestas seguras para el cliente."""
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, UnsupportedOracleDomainError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail="Parámetros de consulta inválidos.")
    return HTTPException(
        status_code=502,
        detail=f"El oráculo de {domain} no está disponible temporalmente.",
    )
