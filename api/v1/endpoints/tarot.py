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
logger = get_logger("TarotAPI")


class TarotRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    depth: Depth = 1


@router.post("/analysis", response_model=InterpretationResponse)
async def get_tarot_reading(
    request: TarotRequest,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    try:
        service = OracleService(db)
        result = await service.consult(
            domain=OracleDomain.TAROT,
            query=request.query,
            depth=depth_enum(request.depth),
            user_id=current_user,
            context={"query": request.query},
        )
        return result
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Error en consulta de tarot para %s", current_user)
        raise handle_service_error("tarot", exc) from exc
