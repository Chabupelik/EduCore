from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.dependencies import RequireAdmin
from app.schemas.audit import ActionLogListResponse
from app.services.audit_service import AuditSrv

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=ActionLogListResponse)
async def list_audit_logs(
    _admin: RequireAdmin,
    service: AuditSrv,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    entity_type: str | None = Query(default=None),
    action: str | None = Query(default=None),
    username: str | None = Query(default=None),
) -> ActionLogListResponse:
    return await service.list_logs(
        limit=limit,
        offset=offset,
        entity_type=entity_type,
        action=action,
        username=username,
    )
