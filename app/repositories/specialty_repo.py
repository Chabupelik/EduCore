from __future__ import annotations

from sqlalchemy import select

from app.models.department import Department
from app.models.specialty import Specialty
from app.repositories.base import BaseRepository


class SpecialtyRepository(BaseRepository[Specialty]):
    model = Specialty

    async def get_by_code(self, code: str) -> Specialty | None:
        stmt = select(Specialty).where(Specialty.code == code)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_with_departments(
        self, department_id: int | None = None
    ) -> list[tuple[Specialty, str]]:
        stmt = (
            select(Specialty, Department.name)
            .join(Department, Specialty.department_id == Department.id)
            .order_by(Specialty.code, Specialty.name)
        )
        if department_id is not None:
            stmt = stmt.where(Specialty.department_id == department_id)
        return [(row[0], row[1]) for row in (await self.session.execute(stmt)).all()]

    async def get_with_department(
        self, specialty_id: int
    ) -> tuple[Specialty, str] | None:
        stmt = (
            select(Specialty, Department.name)
            .join(Department, Specialty.department_id == Department.id)
            .where(Specialty.id == specialty_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return (row[0], row[1]) if row else None
