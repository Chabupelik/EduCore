from __future__ import annotations

from sqlalchemy import func, select

from app.models.curriculum import CurriculumItem
from app.models.department import Department
from app.models.discipline import Discipline
from app.models.grade_record import GradeRecord
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.student import Student
from app.models.teacher import Teacher
from app.repositories.base import BaseRepository


class GradeRecordRepository(BaseRepository[GradeRecord]):
    model = GradeRecord

    async def get_by_key(
        self,
        student_id: int,
        curriculum_item_id: int,
        attempt: int,
        *,
        for_update: bool = False,
    ) -> GradeRecord | None:
        stmt = select(GradeRecord).where(
            GradeRecord.student_id == student_id,
            GradeRecord.curriculum_item_id == curriculum_item_id,
            GradeRecord.attempt == attempt,
        )
        if for_update:
            bind = self.session.get_bind()
            if bind is not None and bind.dialect.name == "postgresql":
                stmt = stmt.with_for_update()
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_max_attempt(self, student_id: int, curriculum_item_id: int) -> int:
        stmt = select(func.coalesce(func.max(GradeRecord.attempt), 0)).where(
            GradeRecord.student_id == student_id,
            GradeRecord.curriculum_item_id == curriculum_item_id,
        )
        return int((await self.session.execute(stmt)).scalar_one())

    async def list_enriched(
        self,
        *,
        student_id: int | None = None,
        group_id: int | None = None,
        curriculum_item_id: int | None = None,
        semester: int | None = None,
        teacher_id: int | None = None,
    ) -> list[
        tuple[
            GradeRecord,
            Student,
            Group,
            CurriculumItem,
            Discipline,
            Teacher,
        ]
    ]:
        stmt = (
            select(
                GradeRecord,
                Student,
                Group,
                CurriculumItem,
                Discipline,
                Teacher,
            )
            .join(Student, GradeRecord.student_id == Student.id)
            .join(Group, Student.group_id == Group.id)
            .join(
                CurriculumItem,
                GradeRecord.curriculum_item_id == CurriculumItem.id,
            )
            .join(Discipline, CurriculumItem.discipline_id == Discipline.id)
            .join(Teacher, GradeRecord.teacher_id == Teacher.id)
            .order_by(
                CurriculumItem.semester,
                Group.name,
                Student.last_name,
                Student.first_name,
                Discipline.name,
                GradeRecord.attempt,
            )
        )
        if student_id is not None:
            stmt = stmt.where(GradeRecord.student_id == student_id)
        if group_id is not None:
            stmt = stmt.where(Student.group_id == group_id)
        if curriculum_item_id is not None:
            stmt = stmt.where(GradeRecord.curriculum_item_id == curriculum_item_id)
        if semester is not None:
            stmt = stmt.where(CurriculumItem.semester == semester)
        if teacher_id is not None:
            stmt = stmt.where(GradeRecord.teacher_id == teacher_id)

        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows]

    async def get_enriched(
        self, record_id: int
    ) -> (
        tuple[
            GradeRecord,
            Student,
            Group,
            CurriculumItem,
            Discipline,
            Teacher,
        ]
        | None
    ):
        stmt = (
            select(
                GradeRecord,
                Student,
                Group,
                CurriculumItem,
                Discipline,
                Teacher,
            )
            .join(Student, GradeRecord.student_id == Student.id)
            .join(Group, Student.group_id == Group.id)
            .join(
                CurriculumItem,
                GradeRecord.curriculum_item_id == CurriculumItem.id,
            )
            .join(Discipline, CurriculumItem.discipline_id == Discipline.id)
            .join(Teacher, GradeRecord.teacher_id == Teacher.id)
            .where(GradeRecord.id == record_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        return (row[0], row[1], row[2], row[3], row[4], row[5]) if row else None

    async def list_for_group_and_item(
        self, group_id: int, curriculum_item_id: int
    ) -> list[tuple[GradeRecord, Teacher]]:
        stmt = (
            select(GradeRecord, Teacher)
            .join(Student, GradeRecord.student_id == Student.id)
            .join(Teacher, GradeRecord.teacher_id == Teacher.id)
            .where(
                Student.group_id == group_id,
                GradeRecord.curriculum_item_id == curriculum_item_id,
            )
            .order_by(GradeRecord.student_id, GradeRecord.attempt)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1]) for r in rows]

    async def list_all_for_reports(
        self,
        *,
        department_id: int | None = None,
        specialty_id: int | None = None,
        group_id: int | None = None,
    ) -> list[tuple[GradeRecord, Student, Group, Specialty, Department]]:
        stmt = (
            select(GradeRecord, Student, Group, Specialty, Department)
            .join(Student, GradeRecord.student_id == Student.id)
            .join(Group, Student.group_id == Group.id)
            .join(Specialty, Group.specialty_id == Specialty.id)
            .join(Department, Specialty.department_id == Department.id)
        )
        if department_id is not None:
            stmt = stmt.where(Specialty.department_id == department_id)
        if specialty_id is not None:
            stmt = stmt.where(Group.specialty_id == specialty_id)
        if group_id is not None:
            stmt = stmt.where(Student.group_id == group_id)

        rows = (await self.session.execute(stmt)).all()
        return [(r[0], r[1], r[2], r[3], r[4]) for r in rows]
