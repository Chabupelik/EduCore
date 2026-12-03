from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    GroupCreateRequest,
    GroupResponse,
    GroupUpdateRequest,
)
from app.services.catalog_service import CatalogSrv

router = APIRouter(prefix="/groups", tags=["groups"])


@router.get("", response_model=list[GroupResponse])
async def list_groups(
    _user: CurrentUser,
    service: CatalogSrv,
    specialty_id: int | None = Query(default=None, ge=1),
    department_id: int | None = Query(default=None, ge=1),
) -> list[GroupResponse]:
    return await service.list_groups(
        specialty_id=specialty_id,
        department_id=department_id,
    )


@router.post("", response_model=GroupResponse, status_code=status.HTTP_201_CREATED)
async def create_group(
    body: GroupCreateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> GroupResponse:
    return await service.create_group(body, staff)


@router.put("/{group_id}", response_model=GroupResponse)
async def update_group(
    group_id: int,
    body: GroupUpdateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> GroupResponse:
    return await service.update_group(group_id, body, staff)


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_group(
    group_id: int,
    staff: RequireStaff,
    service: CatalogSrv,
) -> Response:
    await service.delete_group(group_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
