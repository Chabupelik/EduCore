from __future__ import annotations

from sqlalchemy import select

from app.models.curriculum import CurriculumItem
from app.models.discipline import Discipline
from app.models.specialty import Specialty
from app.repositories.base import BaseRepository


class CurriculumRepository(BaseRepository[CurriculumItem]):
    model = CurriculumItem

    async def get_by_key(
        self, specialty_id: int, discipline_id: int, semester: int
    ) -> CurriculumItem | None:
        stmt = select(CurriculumItem).where(
            CurriculumItem.specialty_id == specialty_id,
            CurriculumItem.discipline_id == discipline_id,
            CurriculumItem.semester == semester,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_enriched(
        self,
        *,
        specialty_id: int | None = None,
        discipline_id: int | None = None,
        semester: int | None = None,
    ) -> list[tuple[CurriculumItem, Specialty, Discipline]]:
        stmt = (
            select(CurriculumItem, Specialty, Discipline)
            .join(Specialty, CurriculumItem.specialty_id == Specialty.id)
            .join(Discipline, CurriculumItem.discipline_id == Discipline.id)
            .order_by(
                Specialty.code,
                CurriculumItem.semester,
                Discipline.name,
            )
        )
        if specialty_id is not None:
            stmt = stmt.where(CurriculumItem.specialty_id == specialty_id)
        if discipline_id is not None:
            stmt = stmt.where(CurriculumItem.discipline_id == discipline_id)
        if semester is not None:
            stmt = stmt.where(CurriculumItem.semester == semester)

        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1], r[2]) for r in rows]

    async def get_enriched(
        self, item_id: int
    ) -> tuple[CurriculumItem, Specialty, Discipline] | None:
        stmt = (
            select(CurriculumItem, Specialty, Discipline)
            .join(Specialty, CurriculumItem.specialty_id == Specialty.id)
            .join(Discipline, CurriculumItem.discipline_id == Discipline.id)
            .where(CurriculumItem.id == item_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return (row[0], row[1], row[2]) if row else None
