from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencies import CurrentUser, RateLimiter, SessionToken
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
    SetupAdminRequest,
    SetupStatusResponse,
)
from app.services.auth_service import AuthSrv

router = APIRouter(prefix="/auth", tags=["auth"])

_login_rate_limit = Depends(RateLimiter(max_requests=20, window_seconds=60))


@router.get("/setup-status", response_model=SetupStatusResponse)
async def get_setup_status(service: AuthSrv) -> SetupStatusResponse:
    return await service.get_setup_status()


@router.post(
    "/setup",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[_login_rate_limit],
)
async def setup_initial_admin(
    body: SetupAdminRequest,
    service: AuthSrv,
) -> AuthSessionResponse:
    return await service.setup_initial_admin(body)


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[_login_rate_limit],
)
async def login(
    body: LoginRequest,
    service: AuthSrv,
) -> AuthSessionResponse:
    return await service.login(body)


@router.get("/me", response_model=CurrentUserResponse)
async def get_me(
    current_user: CurrentUser,
    service: AuthSrv,
) -> CurrentUserResponse:
    return await service.get_me(current_user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def logout(
    current_user: CurrentUser,
    token: SessionToken,
    service: AuthSrv,
) -> Response:
    await service.logout(token, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    response_model=None,
)
async def change_password(
    body: ChangePasswordRequest,
    current_user: CurrentUser,
    token: SessionToken,
    service: AuthSrv,
) -> Response:
    await service.change_password(body, current_user, token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
