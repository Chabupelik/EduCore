from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.models.enums import StudentStatus
from app.schemas.academics import (
    StudentCreateRequest,
    StudentResponse,
    StudentUpdateRequest,
)
from app.services.student_service import StudentSrv

router = APIRouter(prefix="/students", tags=["students"])


@router.get("", response_model=list[StudentResponse])
async def list_students(
    _user: CurrentUser,
    service: StudentSrv,
    group_id: int | None = Query(default=None, ge=1),
    specialty_id: int | None = Query(default=None, ge=1),
    department_id: int | None = Query(default=None, ge=1),
    status_filter: StudentStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None),
) -> list[StudentResponse]:
    return await service.list_students(
        group_id=group_id,
        specialty_id=specialty_id,
        department_id=department_id,
        status_filter=status_filter,
        search=search,
    )


@router.get("/{student_id}", response_model=StudentResponse)
async def get_student(
    student_id: int,
    _user: CurrentUser,
    service: StudentSrv,
) -> StudentResponse:
    return await service.get_student(student_id)


@router.post("", response_model=StudentResponse, status_code=status.HTTP_201_CREATED)
async def create_student(
    body: StudentCreateRequest,
    staff: RequireStaff,
    service: StudentSrv,
) -> StudentResponse:
    return await service.create_student(body, staff)


@router.put("/{student_id}", response_model=StudentResponse)
async def update_student(
    student_id: int,
    body: StudentUpdateRequest,
    staff: RequireStaff,
    service: StudentSrv,
) -> StudentResponse:
    return await service.update_student(student_id, body, staff)


@router.delete(
    "/{student_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_student(
    student_id: int,
    staff: RequireStaff,
    service: StudentSrv,
) -> Response:
    await service.delete_student(student_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
