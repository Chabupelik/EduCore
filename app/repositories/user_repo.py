from __future__ import annotations

from sqlalchemy import func, select

from app.models.enums import UserRole
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def count_all(self) -> int:
        stmt = select(func.count()).select_from(User)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def lock_active_admins_for_update(self) -> None:
        """На PostgreSQL блокирует строки активных админов на время транзакции."""
        bind = self.session.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            stmt = (
                select(User.id)
                .where(User.role == UserRole.admin.value, User.is_active.is_(True))
                .with_for_update()
            )
            await self.session.execute(stmt)

    async def count_active_admins(self) -> int:
        stmt = (
            select(func.count())
            .select_from(User)
            .where(User.role == UserRole.admin.value, User.is_active.is_(True))
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def list_all(self) -> list[User]:
        stmt = select(User).order_by(User.last_name, User.first_name, User.id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
