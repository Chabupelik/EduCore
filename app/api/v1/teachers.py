from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    TeacherCreateRequest,
    TeacherResponse,
    TeacherUpdateRequest,
)
from app.services.catalog_service import CatalogSrv

router = APIRouter(prefix="/teachers", tags=["teachers"])


@router.get("", response_model=list[TeacherResponse])
async def list_teachers(
    _user: CurrentUser,
    service: CatalogSrv,
    search: str | None = Query(default=None),
) -> list[TeacherResponse]:
    return await service.list_teachers(search=search)


@router.post("", response_model=TeacherResponse, status_code=status.HTTP_201_CREATED)
async def create_teacher(
    body: TeacherCreateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> TeacherResponse:
    return await service.create_teacher(body, staff)


@router.put("/{teacher_id}", response_model=TeacherResponse)
async def update_teacher(
    teacher_id: int,
    body: TeacherUpdateRequest,
    staff: RequireStaff,
    service: CatalogSrv,
) -> TeacherResponse:
    return await service.update_teacher(teacher_id, body, staff)


@router.delete(
    "/{teacher_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_teacher(
    teacher_id: int,
    staff: RequireStaff,
    service: CatalogSrv,
) -> Response:
    await service.delete_teacher(teacher_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
