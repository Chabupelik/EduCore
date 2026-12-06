import ipaddress
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.requests import HTTPConnection

from app.core.config import get_settings
from app.db.redis_client import RedisClient
from app.models.enums import UserRole
from app.schemas.auth import SessionUser
from app.services.auth_service import AuthSrv

_bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: HTTPConnection) -> str:
    cf_ip = request.headers.get("cf-connecting-ip")
    if cf_ip:
        return cf_ip.strip()

    x_real_ip = request.headers.get("x-real-ip")
    if x_real_ip:
        return x_real_ip.strip()

    x_forwarded_for = request.headers.get("x-forwarded-for")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()

    if request.client and request.client.host:
        return request.client.host

    return "unknown"


def extract_session_token(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)
    ] = None,
    x_session_token: Annotated[str | None, Header(alias="X-Session-Token")] = None,
) -> str | None:
    cookie_token = request.cookies.get(get_settings().session_cookie_name)
    if cookie_token:
        return cookie_token.strip()
    if credentials is not None and credentials.credentials:
        return credentials.credentials
    if x_session_token:
        return x_session_token.strip()
    return None


SessionToken = Annotated[str | None, Depends(extract_session_token)]


async def get_current_user(
    auth_service: AuthSrv,
    token: SessionToken,
) -> SessionUser:
    return await auth_service.authenticate(token)


CurrentUser = Annotated[SessionUser, Depends(get_current_user)]


async def require_staff(current_user: CurrentUser) -> SessionUser:
    if current_user.role not in (UserRole.admin, UserRole.staff):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав: требуется роль методиста или администратора",
        )
    return current_user


RequireStaff = Annotated[SessionUser, Depends(require_staff)]


async def require_admin(current_user: CurrentUser) -> SessionUser:
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Требуются права администратора",
        )
    return current_user


RequireAdmin = Annotated[SessionUser, Depends(require_admin)]


class RateLimiter:
    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds

    async def __call__(
        self,
        request: Request,
        redis: RedisClient,
    ) -> None:
        ip = get_client_ip(request)
        path = request.url.path
        key = f"rate_limit:{ip}:{path}"

        async with redis.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, self.window_seconds, nx=True)
            res = await pipe.execute()

        current_requests = res[0]

        if current_requests > self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Слишком много запросов. Подождите, попробуйте позже.",
            )


rate_limiter = RateLimiter(max_requests=60, window_seconds=60)
RateLimit = Annotated[None, Depends(rate_limiter)]


def _is_internal_ip(raw_ip: str, *, allow_testclient: bool = False) -> bool:
    candidate = raw_ip.strip()
    if allow_testclient and candidate == "testclient":
        return True
    try:
        addr = ipaddress.ip_address(candidate)
    except ValueError:
        return False

    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    if addr.is_unspecified:
        return False
    return addr.is_private or addr.is_loopback


def require_internal_network(request: Request) -> None:
    peer_host = request.client.host if request.client else ""
    x_real_ip = request.headers.get("x-real-ip")
    x_forwarded_for = request.headers.get("x-forwarded-for")

    is_allowed = (
        not request.headers.get("cf-connecting-ip")
        and (x_real_ip is None or _is_internal_ip(x_real_ip))
        and (
            x_forwarded_for is None
            or all(_is_internal_ip(hop) for hop in x_forwarded_for.split(","))
        )
        and _is_internal_ip(peer_host, allow_testclient=True)
    )
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not Found",
        )


RequireInternalNetwork = Annotated[None, Depends(require_internal_network)]
