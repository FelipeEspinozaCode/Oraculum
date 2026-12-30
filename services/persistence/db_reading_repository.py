from datetime import datetime, timezone

from fastapi.encoders import jsonable_encoder
from sqlalchemy import or_

from infrastructure.db.models.reading_model import ReadingModel
from infrastructure.logging import get_logger

logger = get_logger("DBReadingRepository")


def _naive_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


class DBReadingRepository:
    def __init__(self, db_session):
        self.db = db_session

    def save_reading(self, user_id, domain, query, content, metadata=None):
        try:
            safe_metadata = jsonable_encoder(metadata) if metadata else {}
            new_reading = ReadingModel(
                user_id=user_id,
                domain=domain,
                query=query,
                content=content,
                additional_info=safe_metadata,
            )
            self.db.add(new_reading)
            self.db.commit()
            self.db.refresh(new_reading)
            return new_reading
        except Exception as e:
            if self.db:
                self.db.rollback()
            logger.error("Error al guardar lectura: %s", e)
            raise e

    def _filtered_query(
        self,
        user_id: str | None = None,
        domain: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        keyword: str | None = None,
    ):
        query = self.db.query(ReadingModel)
        if user_id:
            query = query.filter(ReadingModel.user_id == user_id)
        if domain:
            query = query.filter(ReadingModel.domain == domain)
        date_from = _naive_utc(date_from)
        date_to = _naive_utc(date_to)
        if date_from:
            query = query.filter(ReadingModel.timestamp >= date_from)
        if date_to:
            query = query.filter(ReadingModel.timestamp <= date_to)
        if keyword:
            pattern = f"%{keyword.strip()}%"
            query = query.filter(
                or_(
                    ReadingModel.query.ilike(pattern),
                    ReadingModel.content.ilike(pattern),
                )
            )
        return query

    def get_user_history(
        self,
        user_id: str = None,
        limit: int = 20,
        skip: int = 0,
        domain: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        keyword: str | None = None,
    ):
        try:
            query = self._filtered_query(
                user_id=user_id,
                domain=domain,
                date_from=date_from,
                date_to=date_to,
                keyword=keyword,
            )
            return (
                query.order_by(ReadingModel.id.desc())
                .offset(skip)
                .limit(limit)
                .all()
            )
        except Exception as e:
            logger.error("Error al leer historial del usuario %s: %s", user_id, e)
            return []

    def count_user_history(
        self,
        user_id: str = None,
        domain: str | None = None,
        date_from: datetime | None = None,
        date_to: datetime | None = None,
        keyword: str | None = None,
    ) -> int:
        query = self._filtered_query(
            user_id=user_id,
            domain=domain,
            date_from=date_from,
            date_to=date_to,
            keyword=keyword,
        )
        return query.count()

    def get_by_id(self, reading_id: int, user_id: str | None = None):
        query = self.db.query(ReadingModel).filter(ReadingModel.id == reading_id)
        if user_id:
            query = query.filter(ReadingModel.user_id == user_id)
        return query.first()

    def delete(self, reading_id: int, user_id: str | None = None) -> bool:
        reading = self.get_by_id(reading_id, user_id=user_id)
        if not reading:
            return False
        self.db.delete(reading)
        self.db.commit()
        try:
            from services.remote.http_remote_engine import HTTPRemoteEngine

            HTTPRemoteEngine.invalidate_cache()
        except Exception:
            logger.exception("No se pudo invalidar la caché remota tras eliminar lectura")
        return True
