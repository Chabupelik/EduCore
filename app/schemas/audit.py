from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ActionLogResponse(BaseModel):
    id: int
    user_id: int | None
    username: str
    action: str
    entity_type: str
    entity_id: int | None
    details: str | None
    created_at: datetime


class ActionLogListResponse(BaseModel):
    items: list[ActionLogResponse]
    total: int
