from __future__ import annotations

from sqlalchemy import select

from app.models.department import Department
from app.repositories.base import BaseRepository


class DepartmentRepository(BaseRepository[Department]):
    model = Department

    async def get_by_name(self, name: str) -> Department | None:
        stmt = select(Department).where(Department.name == name)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_all(self) -> list[Department]:
        stmt = select(Department).order_by(Department.name, Department.id)
        return list((await self.session.execute(stmt)).scalars().all())
