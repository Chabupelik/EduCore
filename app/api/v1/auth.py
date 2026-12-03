from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.dependencies import CurrentUser, RateLimiter, SessionToken
from app.core.config import get_settings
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


def _is_secure_cookie(request: Request) -> bool:
    settings = get_settings()
    if settings.cookie_secure is not None:
        return settings.cookie_secure
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    if forwarded_proto:
        return forwarded_proto.split(",")[0].strip().lower() == "https"
    return request.url.scheme == "https"


def _set_session_cookie(
    response: Response, request: Request, token: str, max_age: int
) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=_is_secure_cookie(request),
        path="/",
    )


def _clear_session_cookie(response: Response, request: Request) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        samesite="lax",
        secure=_is_secure_cookie(request),
        path="/",
    )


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
    request: Request,
    response: Response,
    service: AuthSrv,
) -> AuthSessionResponse:
    token, session_data = await service.setup_initial_admin(body)
    _set_session_cookie(response, request, token, session_data.expires_in_seconds)
    return session_data


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    dependencies=[_login_rate_limit],
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    service: AuthSrv,
) -> AuthSessionResponse:
    token, session_data = await service.login(body)
    _set_session_cookie(response, request, token, session_data.expires_in_seconds)
    return session_data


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
    request: Request,
    current_user: CurrentUser,
    token: SessionToken,
    service: AuthSrv,
) -> Response:
    await service.logout(token, current_user)
    resp = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_session_cookie(resp, request)
    return resp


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
