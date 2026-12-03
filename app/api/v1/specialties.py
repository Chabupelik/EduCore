from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    SpecialtyCreateRequest,
    SpecialtyResponse,
    SpecialtyUpdateRequest,
)
from app.services.catalog_service import CatalogSrv

router = APIRouter(prefix="/specialties", tags=["specialties"])


@router.get("", response_model=list[SpecialtyResponse])
async def list_specialties(
    _user: CurrentUser,
    service: CatalogSrv,
    department_id: int | None = Query(default=None, ge=1),
) -> list[SpecialtyResponse]:
    return await service.list_specialties(department_id=department_id)


@router.post("", response_model=SpecialtyResponse, status_code=status.HTTP_201_CREATED)
async def create_specialty(
    body: SpecialtyCreateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> SpecialtyResponse:
    return await service.create_specialty(body, staff)


@router.put("/{specialty_id}", response_model=SpecialtyResponse)
async def update_specialty(
    specialty_id: int,
    body: SpecialtyUpdateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> SpecialtyResponse:
    return await service.update_specialty(specialty_id, body, staff)


@router.delete(
    "/{specialty_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_specialty(
    specialty_id: int,
    staff: RequireStaff,
    service: CatalogSrv,
) -> Response:
    await service.delete_specialty(specialty_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
