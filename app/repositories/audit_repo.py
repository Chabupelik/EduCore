from __future__ import annotations

from sqlalchemy import func, select

from app.models.audit import ActionLog
from app.repositories.base import BaseRepository


class AuditRepository(BaseRepository[ActionLog]):
    model = ActionLog

    async def list_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        entity_type: str | None = None,
        action: str | None = None,
        username: str | None = None,
    ) -> tuple[list[ActionLog], int]:
        filters = []
        if entity_type:
            filters.append(ActionLog.entity_type == entity_type)
        if action:
            filters.append(ActionLog.action == action)
        if username:
            filters.append(ActionLog.username.ilike(f"%{username}%"))

        count_stmt = select(func.count()).select_from(ActionLog)
        data_stmt = (
            select(ActionLog)
            .order_by(ActionLog.created_at.desc(), ActionLog.id.desc())
            .limit(limit)
            .offset(offset)
        )
        for f in filters:
            count_stmt = count_stmt.where(f)
            data_stmt = data_stmt.where(f)

        total = int((await self.session.execute(count_stmt)).scalar_one())
        items = list((await self.session.execute(data_stmt)).scalars().all())
        return items, total
