from __future__ import annotations

from sqlalchemy import or_, select

from app.models.discipline import Discipline
from app.repositories.base import BaseRepository


class DisciplineRepository(BaseRepository[Discipline]):
    model = Discipline

    async def get_by_name(self, name: str) -> Discipline | None:
        stmt = select(Discipline).where(Discipline.name == name)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_code(self, code: str) -> Discipline | None:
        stmt = select(Discipline).where(Discipline.code == code)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_all(self, search: str | None = None) -> list[Discipline]:
        stmt = select(Discipline).order_by(Discipline.name, Discipline.id)
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Discipline.name.ilike(term),
                    Discipline.code.ilike(term),
                )
            )
        return list((await self.session.execute(stmt)).scalars().all())
