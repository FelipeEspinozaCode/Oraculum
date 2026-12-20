from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, field_serializer


class ReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[str] = None
    domain: str
    query: str
    content: str
    additional_info: Optional[dict[str, Any]] = None
    timestamp: datetime

    @field_serializer("timestamp")
    def serialize_timestamp(self, value: datetime) -> str:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class HistoryResponse(BaseModel):
    status: str = "success"
    user_id: str
    count: int
    total: int
    skip: int
    limit: int
    items: list[ReadingOut]
