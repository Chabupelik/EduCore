from __future__ import annotations

from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import distributed_mutex, pg_advisory_xact_lock
from app.core.security import hash_password
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import SessionUser
from app.schemas.user import UserCreateRequest, UserResponse, UserUpdateRequest
from app.services.audit_service import AuditService
from app.services.auth_service import format_full_name, invalidate_user_sessions
from app.services.common import commit_or_conflict


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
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


class UserService:
    """Управление учётными записями сотрудников и администраторов."""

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

    async def list_users(self) -> list[UserResponse]:
        users = await self.user_repo.list_all()
        return [_to_user_response(u) for u in users]

    async def create_user(
        self, body: UserCreateRequest, actor: SessionUser
    ) -> UserResponse:
        username = body.username.strip()
        async with distributed_mutex(self.redis, f"users:create:{username}"):
            await pg_advisory_xact_lock(self.session, f"users:create:{username}")
            if await self.user_repo.get_by_username(username) is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Пользователь '{username}' уже существует",
                )

            user = User(
                username=username,
                last_name=body.last_name.strip(),
                first_name=body.first_name.strip(),
                middle_name=body.middle_name.strip() if body.middle_name else None,
                password_hash=hash_password(body.password),
                role=body.role.value,
                is_active=body.is_active,
            )
            self.user_repo.add(user)
            await self.user_repo.flush()
            self.audit_service.record(
                actor=actor,
                action="create_user",
                entity_type="user",
                entity_id=user.id,
                details=f"username={user.username}, role={user.role}",
            )
            await commit_or_conflict(
                self.session, f"Пользователь '{username}' уже существует"
            )
            await self.user_repo.refresh(user)
            return _to_user_response(user)

    async def update_user(
        self, user_id: int, body: UserUpdateRequest, actor: SessionUser
    ) -> UserResponse:
        async with distributed_mutex(self.redis, "users:admin_guard"):
            await pg_advisory_xact_lock(self.session, "users:admin_guard")
            await self.user_repo.lock_active_admins_for_update()

            user = await self.user_repo.get_by_id(user_id)
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Пользователь не найден",
                )

            if user.id == actor.id:
                if body.is_active is False:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Нельзя деактивировать самого себя",
                    )
                if body.role is not None and body.role != UserRole.admin:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Нельзя понизить собственную роль администратора",
                    )

            was_active_admin = user.role == UserRole.admin.value and user.is_active
            next_role = body.role.value if body.role is not None else user.role
            next_active = (
                body.is_active if body.is_active is not None else user.is_active
            )
            will_be_active_admin = next_role == UserRole.admin.value and next_active

            if was_active_admin and not will_be_active_admin:
                if await self.user_repo.count_active_admins() <= 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="В системе должен оставаться хотя бы один активный администратор",
                    )

            should_invalidate = (
                (body.role is not None and body.role.value != user.role)
                or (body.is_active is not None and body.is_active != user.is_active)
                or body.password is not None
            )

            if body.last_name is not None:
                user.last_name = body.last_name.strip()
            if body.first_name is not None:
                user.first_name = body.first_name.strip()
            if "middle_name" in body.model_fields_set:
                user.middle_name = (
                    body.middle_name.strip() if body.middle_name else None
                )
            if body.role is not None:
                user.role = body.role.value
            if body.is_active is not None:
                user.is_active = body.is_active
            if body.password is not None:
                user.password_hash = hash_password(body.password)

            self.audit_service.record(
                actor=actor,
                action="update_user",
                entity_type="user",
                entity_id=user.id,
                details=f"username={user.username}, role={user.role}, active={user.is_active}",
            )
            await self.session.commit()
            await self.user_repo.refresh(user)

        if should_invalidate:
            await invalidate_user_sessions(user.id, self.redis)

        return _to_user_response(user)

    async def delete_user(self, user_id: int, actor: SessionUser) -> None:
        if user_id == actor.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Нельзя удалить собственную учётную запись",
            )
        async with distributed_mutex(self.redis, "users:admin_guard"):
            await pg_advisory_xact_lock(self.session, "users:admin_guard")
            await self.user_repo.lock_active_admins_for_update()

            user = await self.user_repo.get_by_id(user_id)
            if user is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Пользователь не найден",
                )
            if user.role == UserRole.admin.value and user.is_active:
                if await self.user_repo.count_active_admins() <= 1:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Нельзя удалить последнего активного администратора",
                    )

            username = user.username
            try:
                await self.user_repo.delete(user)
                self.audit_service.record(
                    actor=actor,
                    action="delete_user",
                    entity_type="user",
                    entity_id=user_id,
                    details=f"username={username}",
                )
                await self.session.commit()
            except IntegrityError as err:
                await self.session.rollback()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Невозможно удалить пользователя из-за связанных записей",
                ) from err

        await invalidate_user_sessions(user_id, self.redis)


def get_user_service(session: DbSession, redis: RedisClient) -> UserService:
    return UserService(
        session=session,
        user_repo=UserRepository(session),
        audit_service=AuditService(AuditRepository(session)),
        redis_client=redis,
    )


UserSrv = Annotated[UserService, Depends(get_user_service)]
