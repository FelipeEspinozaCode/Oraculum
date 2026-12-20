from typing import Literal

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
logger = get_logger("NumerologyAPI")


class NumerologyRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    birth_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    calculation_type: Literal["life_path", "expression", "soul_urge", "full"] = "life_path"
    depth: Depth = 3


@router.post("/analysis", response_model=InterpretationResponse)
async def get_numerology_analysis(
    request: NumerologyRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    try:
        service = OracleService(db)
        query = (
            f"Numerología de {request.full_name}, nacido el {request.birth_date}, "
            f"cálculo: {request.calculation_type}"
        )
        result = await service.consult(
            domain=OracleDomain.NUMEROLOGY,
            query=query,
            depth=depth_enum(request.depth),
            user_id=current_user,
            context={
                "full_name": request.full_name,
                "birth_date": request.birth_date,
                "calculation_type": request.calculation_type,
            },
        )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error en consulta de numerología para %s", current_user)
        raise handle_service_error("numerología", exc) from exc
