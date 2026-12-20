from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from services.results.semantic import SemanticResult


class InterpretationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    domain: str = Field(
        ...,
        description="El dominio del oráculo consultado",
        json_schema_extra={"example": "tarot"},
    )
    depth: int = Field(
        ...,
        description="Nivel de profundidad de la interpretación",
        json_schema_extra={"example": 1},
    )
    semantic: SemanticResult = Field(..., description="Datos simbólicos del motor")
    narrative: str = Field(..., description="La narrativa generada por la IA")
    owner_id: Optional[str] = Field(None, description="Usuario dueño de la lectura")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HistoryFilters(BaseModel):
    domain: Optional[str] = Field(None, json_schema_extra={"example": "astrology"})
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    keyword: Optional[str] = Field(None, description="Palabra clave para buscar en las consultas")
    skip: int = Field(0, ge=0)
    limit: int = Field(20, ge=1, le=100)


class GenericResponse(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "success"})
    message: str = Field(..., json_schema_extra={"example": "Operación completada"})
