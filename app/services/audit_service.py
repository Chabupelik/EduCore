from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.db.database import DbSession
from app.models.audit import ActionLog
from app.repositories.audit_repo import AuditRepository
from app.schemas.audit import ActionLogListResponse, ActionLogResponse
from app.schemas.auth import SessionUser


class AuditService:
    """Сервис записи и просмотра журнала действий."""

    def __init__(self, audit_repo: AuditRepository) -> None:
        self.audit_repo = audit_repo

    def record(
        self,
        *,
        actor: SessionUser | None,
        action: str,
        entity_type: str,
        entity_id: int | None = None,
        details: str | None = None,
        username_override: str | None = None,
    ) -> None:
        username = username_override or (actor.username if actor else "system")
        self.audit_repo.add(
            ActionLog(
                user_id=actor.id if actor else None,
                username=username,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                details=details,
            )
        )

    async def list_logs(
        self,
        *,
        limit: int = 100,
        offset: int = 0,
        entity_type: str | None = None,
        action: str | None = None,
        username: str | None = None,
    ) -> ActionLogListResponse:
        items, total = await self.audit_repo.list_logs(
            limit=limit,
            offset=offset,
            entity_type=entity_type,
            action=action,
            username=username,
        )
        return ActionLogListResponse(
            items=[
                ActionLogResponse(
                    id=log.id,
                    user_id=log.user_id,
                    username=log.username,
                    action=log.action,
                    entity_type=log.entity_type,
                    entity_id=log.entity_id,
                    details=log.details,
                    created_at=log.created_at,
                )
                for log in items
            ],
            total=total,
        )


def get_audit_service(session: DbSession) -> AuditService:
    return AuditService(AuditRepository(session))


AuditSrv = Annotated[AuditService, Depends(get_audit_service)]
