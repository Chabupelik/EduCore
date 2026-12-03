from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    DisciplineCreateRequest,
    DisciplineResponse,
    DisciplineUpdateRequest,
)
from app.services.catalog_service import CatalogSrv

router = APIRouter(prefix="/disciplines", tags=["disciplines"])


@router.get("", response_model=list[DisciplineResponse])
async def list_disciplines(
    _user: CurrentUser,
    service: CatalogSrv,
    search: str | None = Query(default=None),
) -> list[DisciplineResponse]:
    return await service.list_disciplines(search=search)


@router.post("", response_model=DisciplineResponse, status_code=status.HTTP_201_CREATED)
async def create_discipline(
    body: DisciplineCreateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> DisciplineResponse:
    return await service.create_discipline(body, staff)


@router.put("/{discipline_id}", response_model=DisciplineResponse)
async def update_discipline(
    discipline_id: int,
    body: DisciplineUpdateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> DisciplineResponse:
    return await service.update_discipline(discipline_id, body, staff)


@router.delete(
    "/{discipline_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_discipline(
    discipline_id: int,
    staff: RequireStaff,
    service: CatalogSrv,
) -> Response:
    await service.delete_discipline(discipline_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
