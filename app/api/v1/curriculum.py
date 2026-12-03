from __future__ import annotations

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CurrentUser, RequireStaff
from app.schemas.academics import (
    CurriculumCreateRequest,
    CurriculumResponse,
    CurriculumUpdateRequest,
)
from app.services.curriculum_service import CurriculumSrv

router = APIRouter(prefix="/curriculum", tags=["curriculum"])


@router.get("", response_model=list[CurriculumResponse])
async def list_curriculum(
    _user: CurrentUser,
    service: CurriculumSrv,
    specialty_id: int | None = Query(default=None, ge=1),
    discipline_id: int | None = Query(default=None, ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
) -> list[CurriculumResponse]:
    return await service.list_items(
        specialty_id=specialty_id,
        discipline_id=discipline_id,
        semester=semester,
    )


@router.post("", response_model=CurriculumResponse, status_code=status.HTTP_201_CREATED)
async def create_curriculum_item(
    body: CurriculumCreateRequest,
    staff: RequireStaff,
    service: CurriculumSrv,
) -> CurriculumResponse:
    return await service.create_item(body, staff)


@router.put("/{item_id}", response_model=CurriculumResponse)
async def update_curriculum_item(
    item_id: int,
    body: CurriculumUpdateRequest,
    staff: RequireStaff,
    service: CurriculumSrv,
) -> CurriculumResponse:
    return await service.update_item(item_id, body, staff)


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_curriculum_item(
    item_id: int,
    staff: RequireStaff,
    service: CurriculumSrv,
) -> Response:
    await service.delete_item(item_id, staff)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
