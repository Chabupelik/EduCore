from __future__ import annotations

from collections import defaultdict
from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import (
    REPORTS_NS,
    VersionedCache,
    distributed_mutex,
    pg_advisory_xact_lock,
)
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.curriculum import CurriculumItem
from app.models.discipline import Discipline
from app.models.enums import ExamType, GradeValue
from app.models.grade_record import GradeRecord
from app.models.group import Group
from app.models.student import Student
from app.models.teacher import Teacher
from app.repositories.audit_repo import AuditRepository
from app.repositories.curriculum_repo import CurriculumRepository
from app.repositories.grade_repo import GradeRecordRepository
from app.repositories.group_repo import GroupRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.teacher_repo import TeacherRepository
from app.schemas.auth import SessionUser
from app.schemas.grade import (
    BatchSheetRequest,
    GradeCreateRequest,
    GradeRecordResponse,
    GradeUpdateRequest,
    GroupSheetContextResponse,
    SheetStudentContext,
)
from app.services.audit_service import AuditService
from app.services.auth_service import format_full_name
from app.services.common import commit_or_conflict, require_found
from app.services.grade_rules import (
    GRADE_LABELS,
    select_effective_record,
    validate_grade_for_exam_type,
)


def _grade_response(
    record: GradeRecord,
    student: Student,
    group: Group,
    item: CurriculumItem,
    disc: Discipline,
    teacher: Teacher,
) -> GradeRecordResponse:
    return GradeRecordResponse(
        id=record.id,
        student_id=student.id,
        student_full_name=format_full_name(
            student.last_name, student.first_name, student.middle_name
        ),
        record_book_number=student.record_book_number,
        group_id=group.id,
        group_name=group.name,
        curriculum_item_id=item.id,
        discipline_id=disc.id,
        discipline_name=disc.name,
        semester=item.semester,
        exam_type=ExamType(item.exam_type),
        teacher_id=teacher.id,
        teacher_full_name=format_full_name(
            teacher.last_name, teacher.first_name, teacher.middle_name
        ),
        grade=GradeValue(record.grade),
        grade_label=GRADE_LABELS.get(record.grade, record.grade),
        exam_date=record.exam_date,
        attempt=record.attempt,
        created_at=record.created_at,
    )


class GradeService:
    """Управление записями зачётной книжки и экзаменационными ведомостями."""

    def __init__(
        self,
        session: AsyncSession,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.session = session
        self.redis = redis_client
        self.cache = VersionedCache(redis_client)
        self.grade_repo = GradeRecordRepository(session)
        self.student_repo = StudentRepository(session)
        self.group_repo = GroupRepository(session)
        self.curriculum_repo = CurriculumRepository(session)
        self.teacher_repo = TeacherRepository(session)
        self.audit = AuditService(AuditRepository(session))

    async def list_grades(
        self,
        *,
        student_id: int | None = None,
        group_id: int | None = None,
        curriculum_item_id: int | None = None,
        semester: int | None = None,
        teacher_id: int | None = None,
    ) -> list[GradeRecordResponse]:
        rows = await self.grade_repo.list_enriched(
            student_id=student_id,
            group_id=group_id,
            curriculum_item_id=curriculum_item_id,
            semester=semester,
            teacher_id=teacher_id,
        )
        return [_grade_response(*row) for row in rows]

    async def create_grade(
        self, body: GradeCreateRequest, actor: SessionUser
    ) -> GradeRecordResponse:
        student_row = require_found(
            await self.student_repo.get_enriched(body.student_id),
            "Студент не найден",
        )
        student, group, _, _ = student_row
        item_row = require_found(
            await self.curriculum_repo.get_enriched(body.curriculum_item_id),
            "Пункт учебного плана не найден",
        )
        item, _, disc = item_row
        if item.specialty_id != group.specialty_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Выбранная дисциплина не входит в учебный план специальности студента",
            )

        require_found(
            await self.teacher_repo.get_by_id(body.teacher_id),
            "Преподаватель не найден",
        )
        validate_grade_for_exam_type(item.exam_type, body.grade)

        lock_name = f"grade_write:{body.student_id}:{body.curriculum_item_id}"
        async with distributed_mutex(self.redis, lock_name):
            await pg_advisory_xact_lock(self.session, lock_name)
            if body.attempt is None:
                attempt = (
                    await self.grade_repo.get_max_attempt(
                        body.student_id, body.curriculum_item_id
                    )
                    + 1
                )
            else:
                attempt = body.attempt
                existing = await self.grade_repo.get_by_key(
                    body.student_id,
                    body.curriculum_item_id,
                    attempt,
                    for_update=True,
                )
                if existing is not None:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Запись для попытки №{attempt} уже существует",
                    )

            record = GradeRecord(
                student_id=student.id,
                curriculum_item_id=item.id,
                teacher_id=body.teacher_id,
                grade=body.grade.value,
                exam_date=body.exam_date,
                attempt=attempt,
            )
            self.grade_repo.add(record)
            await self.grade_repo.flush()
            self.audit.record(
                actor=actor,
                action="create",
                entity_type="grade_record",
                entity_id=record.id,
                details=(
                    f"student={student.record_book_number}, "
                    f"disc={disc.name}, grade={record.grade}, attempt={attempt}"
                ),
            )
            await commit_or_conflict(
                self.session, "Запись с таким номером попытки уже существует"
            )

        await self.cache.invalidate(REPORTS_NS)
        row = require_found(
            await self.grade_repo.get_enriched(record.id),
            "Запись оценки не найдена",
        )
        return _grade_response(*row)

    async def update_grade(
        self, record_id: int, body: GradeUpdateRequest, actor: SessionUser
    ) -> GradeRecordResponse:
        record = require_found(
            await self.grade_repo.get_by_id(record_id),
            "Запись оценки не найдена",
        )
        item = require_found(
            await self.curriculum_repo.get_by_id(record.curriculum_item_id),
            "Пункт учебного плана не найден",
        )
        if body.teacher_id is not None:
            require_found(
                await self.teacher_repo.get_by_id(body.teacher_id),
                "Преподаватель не найден",
            )
            record.teacher_id = body.teacher_id
        if body.grade is not None:
            validate_grade_for_exam_type(item.exam_type, body.grade)
            record.grade = body.grade.value
        if body.exam_date is not None:
            record.exam_date = body.exam_date
        if body.attempt is not None:
            existing = await self.grade_repo.get_by_key(
                record.student_id, record.curriculum_item_id, body.attempt
            )
            if existing is not None and existing.id != record.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Запись для попытки №{body.attempt} уже существует",
                )
            record.attempt = body.attempt

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="grade_record",
            entity_id=record.id,
            details=f"grade={record.grade}, attempt={record.attempt}",
        )
        await commit_or_conflict(
            self.session, "Запись с таким номером попытки уже существует"
        )
        await self.cache.invalidate(REPORTS_NS)
        row = require_found(
            await self.grade_repo.get_enriched(record.id),
            "Запись оценки не найдена",
        )
        return _grade_response(*row)

    async def delete_grade(self, record_id: int, actor: SessionUser) -> None:
        record = require_found(
            await self.grade_repo.get_by_id(record_id),
            "Запись оценки не найдена",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="grade_record",
            entity_id=record_id,
            details=f"student_id={record.student_id}, item_id={record.curriculum_item_id}",
        )
        await self.grade_repo.delete(record)
        await self.session.commit()
        await self.cache.invalidate(REPORTS_NS)

    async def get_group_sheet_context(
        self, group_id: int, curriculum_item_id: int
    ) -> GroupSheetContextResponse:
        group_row = require_found(
            await self.group_repo.get_enriched(group_id),
            "Группа не найдена",
        )
        group, _, _, _ = group_row
        item_row = require_found(
            await self.curriculum_repo.get_enriched(curriculum_item_id),
            "Пункт учебного плана не найден",
        )
        item, _, disc = item_row
        if item.specialty_id != group.specialty_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Выбранная дисциплина не относится к специальности этой группы",
            )

        student_rows = await self.student_repo.list_enriched(group_id=group_id)
        grade_rows = await self.grade_repo.list_for_group_and_item(
            group_id, curriculum_item_id
        )
        records_by_student: dict[int, list[GradeRecord]] = defaultdict(list)
        for rec, _ in grade_rows:
            records_by_student[rec.student_id].append(rec)

        students_ctx: list[SheetStudentContext] = []
        for student, _, _, _ in student_rows:
            recs = records_by_student.get(student.id, [])
            latest = select_effective_record(recs)
            students_ctx.append(
                SheetStudentContext(
                    student_id=student.id,
                    record_book_number=student.record_book_number,
                    full_name=format_full_name(
                        student.last_name, student.first_name, student.middle_name
                    ),
                    status=student.status,
                    latest_record_id=latest.id if latest else None,
                    latest_grade=GradeValue(latest.grade) if latest else None,
                    latest_exam_date=latest.exam_date if latest else None,
                    latest_teacher_id=latest.teacher_id if latest else None,
                    latest_attempt=latest.attempt if latest else 0,
                    attempts_count=len(recs),
                )
            )

        return GroupSheetContextResponse(
            group_id=group.id,
            group_name=group.name,
            curriculum_item_id=item.id,
            discipline_name=disc.name,
            semester=item.semester,
            exam_type=ExamType(item.exam_type),
            students=students_ctx,
        )

    async def save_group_sheet(
        self, body: BatchSheetRequest, actor: SessionUser
    ) -> list[GradeRecordResponse]:
        group_row = require_found(
            await self.group_repo.get_enriched(body.group_id),
            "Группа не найдена",
        )
        group, _, _, _ = group_row
        item_row = require_found(
            await self.curriculum_repo.get_enriched(body.curriculum_item_id),
            "Пункт учебного плана не найден",
        )
        item, _, disc = item_row
        if item.specialty_id != group.specialty_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Выбранная дисциплина не относится к специальности этой группы",
            )
        require_found(
            await self.teacher_repo.get_by_id(body.teacher_id),
            "Преподаватель не найден",
        )

        group_students = {
            st.id
            for st, _, _, _ in await self.student_repo.list_enriched(group_id=group.id)
        }
        seen_keys: set[tuple[int, int]] = set()
        for entry in body.entries:
            if entry.student_id not in group_students:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Студент ID={entry.student_id} не числится в группе '{group.name}'",
                )
            key = (entry.student_id, entry.attempt)
            if key in seen_keys:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="В ведомости присутствуют дублирующиеся записи для одного студента",
                )
            seen_keys.add(key)
            validate_grade_for_exam_type(item.exam_type, entry.grade)

        sheet_lock = f"grade_sheet:{group.id}:{item.id}"
        saved_ids: list[int] = []
        async with distributed_mutex(self.redis, sheet_lock):
            await pg_advisory_xact_lock(self.session, sheet_lock)
            for entry in body.entries:
                existing = await self.grade_repo.get_by_key(
                    entry.student_id,
                    item.id,
                    entry.attempt,
                    for_update=True,
                )
                if existing is not None:
                    existing.teacher_id = body.teacher_id
                    existing.grade = entry.grade.value
                    existing.exam_date = body.exam_date
                    saved_ids.append(existing.id)
                else:
                    new_rec = GradeRecord(
                        student_id=entry.student_id,
                        curriculum_item_id=item.id,
                        teacher_id=body.teacher_id,
                        grade=entry.grade.value,
                        exam_date=body.exam_date,
                        attempt=entry.attempt,
                    )
                    self.grade_repo.add(new_rec)
                    await self.grade_repo.flush()
                    saved_ids.append(new_rec.id)

            self.audit.record(
                actor=actor,
                action="batch_grade_sheet",
                entity_type="grade_record",
                entity_id=item.id,
                details=(
                    f"group={group.name}, disc={disc.name}, "
                    f"sem={item.semester}, count={len(body.entries)}"
                ),
            )
            await commit_or_conflict(
                self.session, "Конфликт при сохранении ведомости группы"
            )

        await self.cache.invalidate(REPORTS_NS)

        all_group_rows = await self.grade_repo.list_enriched(
            group_id=group.id, curriculum_item_id=item.id
        )
        saved_set = set(saved_ids)
        return [
            _grade_response(*row) for row in all_group_rows if row[0].id in saved_set
        ]


def get_grade_service(session: DbSession, redis: RedisClient) -> GradeService:
    return GradeService(session, redis_client=redis)


GradeSrv = Annotated[GradeService, Depends(get_grade_service)]
