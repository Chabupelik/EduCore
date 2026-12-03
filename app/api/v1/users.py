from __future__ import annotations

from fastapi import APIRouter, Response, status

from app.api.dependencies import RequireAdmin
from app.schemas.user import UserCreateRequest, UserResponse, UserUpdateRequest
from app.services.user_service import UserSrv

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[UserResponse])
async def list_users(
    _admin: RequireAdmin,
    service: UserSrv,
) -> list[UserResponse]:
    return await service.list_users()


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    body: UserCreateRequest,
    admin: RequireAdmin,
    service: UserSrv,
) -> UserResponse:
    return await service.create_user(body, admin)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    body: UserUpdateRequest,
    admin: RequireAdmin,
    service: UserSrv,
) -> UserResponse:
    return await service.update_user(user_id, body, admin)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def delete_user(
    user_id: int,
    admin: RequireAdmin,
    service: UserSrv,
) -> Response:
    await service.delete_user(user_id, admin)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
