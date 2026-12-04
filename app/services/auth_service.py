from __future__ import annotations

import logging
from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import distributed_mutex, pg_advisory_xact_lock
from app.core.config import get_settings
from app.core.security import (
    generate_session_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    CurrentUserResponse,
    LoginRequest,
    SessionUser,
    SetupAdminRequest,
    SetupStatusResponse,
)
from app.services.audit_service import AuditService

logger = logging.getLogger("educore_api")


def _session_key(token: str) -> str:
    return f"session:{token}"


def _user_sessions_key(user_id: int) -> str:
    return f"user_sessions:{user_id}"


def format_full_name(last_name: str, first_name: str, middle_name: str | None) -> str:
    return " ".join(p for p in (last_name, first_name, middle_name) if p)


def to_current_user_response(user: User) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=user.id,
        username=user.username,
        last_name=user.last_name,
        first_name=user.first_name,
        middle_name=user.middle_name,
        full_name=format_full_name(user.last_name, user.first_name, user.middle_name),
        role=UserRole(user.role),
        is_active=user.is_active,
        created_at=user.created_at,
    )


async def invalidate_user_sessions(user_id: int, redis_client: redis.Redis) -> None:
    """Атомарное удаление всех активных сессий пользователя с блокировкой от гонок."""
    async with distributed_mutex(redis_client, f"auth:user_sessions:{user_id}"):
        set_key = _user_sessions_key(user_id)
        tokens = await redis_client.smembers(set_key)
        async with redis_client.pipeline(transaction=True) as pipe:
            for token in tokens:
                pipe.delete(_session_key(token))
            pipe.delete(set_key)
            await pipe.execute()


async def ensure_initial_admin(session: AsyncSession) -> None:
    """Автосоздание первого администратора из .env, если таблица users пуста."""
    settings = get_settings()
    if not settings.initial_admin_username or not settings.initial_admin_password:
        return

    await pg_advisory_xact_lock(session, "auth:setup_admin")
    user_repo = UserRepository(session)
    if await user_repo.count_all() > 0:
        return

    admin = User(
        username=settings.initial_admin_username.strip(),
        last_name="Администратор",
        first_name="Системный",
        middle_name=None,
        password_hash=hash_password(settings.initial_admin_password),
        role=UserRole.admin.value,
        is_active=True,
    )
    user_repo.add(admin)
    await session.flush()
    AuditService(AuditRepository(session)).record(
        actor=None,
        username_override=admin.username,
        action="bootstrap_admin",
        entity_type="user",
        entity_id=admin.id,
        details="Создан стартовый администратор из переменных окружения",
    )
    await session.commit()
    logger.info("Initial admin '%s' bootstrapped from environment", admin.username)


class AuthService:
    """Сервис аутентификации и управления Redis-сессиями."""

    def __init__(
        self,
        session: AsyncSession,
        user_repo: UserRepository,
        audit_service: AuditService,
        redis_client: redis.Redis,
    ) -> None:
        self.session = session
        self.user_repo = user_repo
        self.audit_service = audit_service
        self.redis = redis_client
        self.ttl_seconds = max(get_settings().session_ttl_hours, 1) * 3600

    async def _create_session(self, user: User) -> tuple[str, AuthSessionResponse]:
        token = generate_session_token()
        session_user = SessionUser(
            id=user.id,
            username=user.username,
            last_name=user.last_name,
            first_name=user.first_name,
            middle_name=user.middle_name,
            role=UserRole(user.role),
        )
        set_key = _user_sessions_key(user.id)
        async with distributed_mutex(self.redis, f"auth:user_sessions:{user.id}"):
            async with self.redis.pipeline(transaction=True) as pipe:
                pipe.set(
                    _session_key(token),
                    session_user.model_dump_json(),
                    ex=self.ttl_seconds,
                )
                pipe.sadd(set_key, token)
                pipe.expire(set_key, self.ttl_seconds)
                await pipe.execute()

        return token, AuthSessionResponse(
            expires_in_seconds=self.ttl_seconds,
            user=to_current_user_response(user),
        )

    async def get_setup_status(self) -> SetupStatusResponse:
        total = await self.user_repo.count_all()
        return SetupStatusResponse(needs_setup=total == 0)

    async def setup_initial_admin(
        self, body: SetupAdminRequest
    ) -> tuple[str, AuthSessionResponse]:
        async with distributed_mutex(self.redis, "auth:setup_admin"):
            await pg_advisory_xact_lock(self.session, "auth:setup_admin")
            if await self.user_repo.count_all() > 0:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Первоначальная настройка уже выполнена",
                )

            user = User(
                username=body.username.strip(),
                last_name=body.last_name.strip(),
                first_name=body.first_name.strip(),
                middle_name=body.middle_name.strip() if body.middle_name else None,
                password_hash=hash_password(body.password),
                role=UserRole.admin.value,
                is_active=True,
            )
            self.user_repo.add(user)
            await self.user_repo.flush()
            self.audit_service.record(
                actor=None,
                username_override=user.username,
                action="setup_admin",
                entity_type="user",
                entity_id=user.id,
                details="Создан первый администратор через веб-интерфейс",
            )
            await self.session.commit()
            await self.user_repo.refresh(user)
        return await self._create_session(user)

    async def login(self, body: LoginRequest) -> tuple[str, AuthSessionResponse]:
        user = await self.user_repo.get_by_username(body.username.strip())
        if user is None or not verify_password(body.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Неверный логин или пароль",
            )
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Учётная запись деактивирована",
            )

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(body.password)

        self.audit_service.record(
            actor=SessionUser(
                id=user.id,
                username=user.username,
                last_name=user.last_name,
                first_name=user.first_name,
                middle_name=user.middle_name,
                role=UserRole(user.role),
            ),
            action="login",
            entity_type="session",
            entity_id=user.id,
        )
        await self.session.commit()
        return await self._create_session(user)

    async def authenticate(self, token: str | None) -> SessionUser:
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Требуется авторизация",
            )

        raw = await self.redis.get(_session_key(token))
        if not raw:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Сессия истекла или недействительна",
            )

        session_user = SessionUser.model_validate_json(raw)
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.expire(_session_key(token), self.ttl_seconds)
            pipe.expire(_user_sessions_key(session_user.id), self.ttl_seconds)
            await pipe.execute()
        return session_user

    async def get_me(self, current_user: SessionUser) -> CurrentUserResponse:
        user = await self.user_repo.get_by_id(current_user.id)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Пользователь не найден или деактивирован",
            )
        return to_current_user_response(user)

    async def logout(self, token: str | None, current_user: SessionUser) -> None:
        if token:
            async with self.redis.pipeline(transaction=True) as pipe:
                pipe.delete(_session_key(token))
                pipe.srem(_user_sessions_key(current_user.id), token)
                await pipe.execute()

    async def change_password(
        self,
        body: ChangePasswordRequest,
        current_user: SessionUser,
        current_token: str | None,
    ) -> None:
        user = await self.user_repo.get_by_id(current_user.id)
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Пользователь не найден",
            )
        if not verify_password(body.current_password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Текущий пароль указан неверно",
            )

        user.password_hash = hash_password(body.new_password)
        self.audit_service.record(
            actor=current_user,
            action="change_password",
            entity_type="user",
            entity_id=user.id,
        )
        await self.session.commit()

        # Инвалидируем все прочие сессии под по-пользовательским мьютексом.
        async with distributed_mutex(self.redis, f"auth:user_sessions:{user.id}"):
            set_key = _user_sessions_key(user.id)
            tokens = await self.redis.smembers(set_key)
            other_tokens = [t for t in tokens if t != current_token]
            if other_tokens:
                async with self.redis.pipeline(transaction=True) as pipe:
                    for t in other_tokens:
                        pipe.delete(_session_key(t))
                        pipe.srem(set_key, t)
                    await pipe.execute()


def get_auth_service(session: DbSession, redis: RedisClient) -> AuthService:
    return AuthService(
        session=session,
        user_repo=UserRepository(session),
        audit_service=AuditService(AuditRepository(session)),
        redis_client=redis,
    )


AuthSrv = Annotated[AuthService, Depends(get_auth_service)]
