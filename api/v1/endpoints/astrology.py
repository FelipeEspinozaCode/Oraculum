from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.auth.security import get_current_user
from api.schemas import InterpretationResponse
from api.v1.endpoints.common import Depth, depth_enum, handle_service_error
from infrastructure.db.database import get_db
from infrastructure.logging import get_logger
from oraculum import OracleDomain
from services.oracle_service import OracleService

router = APIRouter()
logger = get_logger("AstrologyAPI")


class AstrologyRequest(BaseModel):
    birth_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    sign: str = Field(..., min_length=3, max_length=20)
    focus: str = Field(default="general", max_length=100)
    depth: Depth = 1


@router.post("/analysis", response_model=InterpretationResponse)
async def get_astrology_reading(
    request: AstrologyRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    try:
        service = OracleService(db)
        query = (
            f"Signo: {request.sign}, Fecha: {request.birth_date}, Foco: {request.focus}"
        )
        result = await service.consult(
            domain=OracleDomain.ASTROLOGY,
            query=query,
            depth=depth_enum(request.depth),
            user_id=current_user,
            context={
                "sign": request.sign,
                "birth_date": request.birth_date,
                "focus": request.focus,
            },
        )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error en consulta de astrología para %s", current_user)
        raise handle_service_error("astrología", exc) from exc
