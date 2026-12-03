from __future__ import annotations

from sqlalchemy import or_, select

from app.models.department import Department
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.student import Student
from app.repositories.base import BaseRepository


class StudentRepository(BaseRepository[Student]):
    model = Student

    async def get_by_record_book(self, record_book_number: str) -> Student | None:
        stmt = select(Student).where(Student.record_book_number == record_book_number)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_enriched(
        self,
        *,
        group_id: int | None = None,
        specialty_id: int | None = None,
        department_id: int | None = None,
        status: str | None = None,
        search: str | None = None,
    ) -> list[tuple[Student, Group, Specialty, Department]]:
        stmt = (
            select(Student, Group, Specialty, Department)
            .join(Group, Student.group_id == Group.id)
            .join(Specialty, Group.specialty_id == Specialty.id)
            .join(Department, Specialty.department_id == Department.id)
            .order_by(
                Group.name,
                Student.last_name,
                Student.first_name,
                Student.middle_name,
            )
        )
        if group_id is not None:
            stmt = stmt.where(Student.group_id == group_id)
        if specialty_id is not None:
            stmt = stmt.where(Group.specialty_id == specialty_id)
        if department_id is not None:
            stmt = stmt.where(Specialty.department_id == department_id)
        if status is not None:
            stmt = stmt.where(Student.status == status)
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Student.last_name.ilike(term),
                    Student.first_name.ilike(term),
                    Student.middle_name.ilike(term),
                    Student.record_book_number.ilike(term),
                )
            )

        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1], r[2], r[3]) for r in rows]

    async def get_enriched(
        self, student_id: int
    ) -> tuple[Student, Group, Specialty, Department] | None:
        stmt = (
            select(Student, Group, Specialty, Department)
            .join(Group, Student.group_id == Group.id)
            .join(Specialty, Group.specialty_id == Specialty.id)
            .join(Department, Specialty.department_id == Department.id)
            .where(Student.id == student_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return (row[0], row[1], row[2], row[3]) if row else None
