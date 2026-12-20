from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.auth.security import get_current_user
from api.history.schemas import HistoryResponse, ReadingOut
from api.schemas import GenericResponse, HistoryFilters
from infrastructure.db.database import get_db
from infrastructure.logging import get_logger
from services.persistence.db_reading_repository import DBReadingRepository

logger = get_logger("HistoryAPI")
router = APIRouter()


@router.get("/", response_model=HistoryResponse)
def get_history(
    filters: HistoryFilters = Depends(),
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    """Obtiene el historial paginado y filtrado del usuario autenticado."""
    repo = DBReadingRepository(db)
    items = repo.get_user_history(user_id=current_user, **filters.model_dump())
    total = repo.count_user_history(
        user_id=current_user,
        domain=filters.domain,
        date_from=filters.date_from,
        date_to=filters.date_to,
        keyword=filters.keyword,
    )

    logger.info(
        "Historial recuperado para usuario: %s (%d/%d registros)",
        current_user,
        len(items),
        total,
    )

    return {
        "status": "success",
        "user_id": current_user,
        "count": len(items),
        "total": total,
        "skip": filters.skip,
        "limit": filters.limit,
        "items": items,
    }


@router.get("/{reading_id}", response_model=ReadingOut)
def get_reading(
    reading_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    repo = DBReadingRepository(db)
    item = repo.get_by_id(reading_id, user_id=current_user)
    if not item:
        raise HTTPException(status_code=404, detail="Lectura no encontrada")
    return item


@router.delete("/{reading_id}", response_model=GenericResponse)
def delete_reading(
    reading_id: int,
    db: Session = Depends(get_db),
    current_user: str = Depends(get_current_user),
):
    repo = DBReadingRepository(db)
    if not repo.delete(reading_id, user_id=current_user):
        raise HTTPException(status_code=404, detail="Lectura no encontrada")
    return {"status": "success", "message": "Lectura eliminada"}
