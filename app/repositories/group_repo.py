from __future__ import annotations

from sqlalchemy import func, select

from app.models.department import Department
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.student import Student
from app.repositories.base import BaseRepository


class GroupRepository(BaseRepository[Group]):
    model = Group

    async def get_by_name(self, name: str) -> Group | None:
        stmt = select(Group).where(Group.name == name)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_enriched(
        self,
        *,
        specialty_id: int | None = None,
        department_id: int | None = None,
    ) -> list[tuple[Group, Specialty, Department, int]]:
        students_count_sq = (
            select(
                Student.group_id,
                func.count(Student.id).label("students_count"),
            )
            .group_by(Student.group_id)
            .subquery()
        )
        stmt = (
            select(
                Group,
                Specialty,
                Department,
                func.coalesce(students_count_sq.c.students_count, 0),
            )
            .join(Specialty, Group.specialty_id == Specialty.id)
            .join(Department, Specialty.department_id == Department.id)
            .outerjoin(students_count_sq, Group.id == students_count_sq.c.group_id)
            .order_by(Group.admission_year.desc(), Group.name)
        )
        if specialty_id is not None:
            stmt = stmt.where(Group.specialty_id == specialty_id)
        if department_id is not None:
            stmt = stmt.where(Specialty.department_id == department_id)

        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1], r[2], int(r[3])) for r in rows]

    async def get_enriched(
        self, group_id: int
    ) -> tuple[Group, Specialty, Department, int] | None:
        students_count_sq = (
            select(
                Student.group_id,
                func.count(Student.id).label("students_count"),
            )
            .where(Student.group_id == group_id)
            .group_by(Student.group_id)
            .subquery()
        )
        stmt = (
            select(
                Group,
                Specialty,
                Department,
                func.coalesce(students_count_sq.c.students_count, 0),
            )
            .join(Specialty, Group.specialty_id == Specialty.id)
            .join(Department, Specialty.department_id == Department.id)
            .outerjoin(students_count_sq, Group.id == students_count_sq.c.group_id)
            .where(Group.id == group_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return (row[0], row[1], row[2], int(row[3])) if row else None
