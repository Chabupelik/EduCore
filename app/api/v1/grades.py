from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.grade import (
    BatchSheetRequest,
    GradeCreateRequest,
    GradeRecordResponse,
    GradeUpdateRequest,
    GroupSheetContextResponse,
)
from app.services.grade_service import GradeSrv

router = APIRouter(prefix="/grades", tags=["grades"])


@router.get("", response_model=list[GradeRecordResponse])
async def list_grades(
    _user: CurrentUser,
    service: GradeSrv,
    student_id: int | None = Query(default=None, ge=1),
    group_id: int | None = Query(default=None, ge=1),
    curriculum_item_id: int | None = Query(default=None, ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
    teacher_id: int | None = Query(default=None, ge=1),
) -> list[GradeRecordResponse]:
    return await service.list_grades(
        student_id=student_id,
        group_id=group_id,
        curriculum_item_id=curriculum_item_id,
        semester=semester,
        teacher_id=teacher_id,
    )


@router.post(
    "", response_model=GradeRecordResponse, status_code=status.HTTP_201_CREATED
)
async def create_grade(
    body: GradeCreateRequest,
    staff: RequireStaff,
    service: GradeSrv,
) -> GradeRecordResponse:
    return await service.create_grade(body, staff)


@router.put("/{record_id}", response_model=GradeRecordResponse)
async def update_grade(
    record_id: int,
    body: GradeUpdateRequest,
    staff: RequireStaff,
    service: GradeSrv,
) -> GradeRecordResponse:
    return await service.update_grade(record_id, body, staff)


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_grade(
    record_id: int,
    staff: RequireStaff,
    service: GradeSrv,
) -> Response:
    await service.delete_grade(record_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sheet-context", response_model=GroupSheetContextResponse)
async def get_sheet_context(
    _user: CurrentUser,
    service: GradeSrv,
    group_id: int = Query(..., ge=1),
    curriculum_item_id: int = Query(..., ge=1),
) -> GroupSheetContextResponse:
    return await service.get_group_sheet_context(group_id, curriculum_item_id)


@router.post("/sheet", response_model=list[GradeRecordResponse])
async def save_group_sheet(
    body: BatchSheetRequest,
    staff: RequireStaff,
    service: GradeSrv,
) -> list[GradeRecordResponse]:
    return await service.save_group_sheet(body, staff)
