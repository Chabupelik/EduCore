from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    DepartmentCreateRequest,
    DepartmentResponse,
    DepartmentUpdateRequest,
)
from app.services.catalog_service import CatalogSrv

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("", response_model=list[DepartmentResponse])
async def list_departments(
    _user: CurrentUser,
    service: CatalogSrv,
) -> list[DepartmentResponse]:
    return await service.list_departments()


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    body: DepartmentCreateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> DepartmentResponse:
    return await service.create_department(body, staff)


@router.put("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: int,
    body: DepartmentUpdateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> DepartmentResponse:
    return await service.update_department(department_id, body, staff)


@router.delete(
    "/{department_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_department(
    department_id: int,
    staff: RequireStaff,
    service: CatalogSrv,
) -> Response:
    await service.delete_department(department_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
