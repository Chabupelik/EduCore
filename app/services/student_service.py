from __future__ import annotations

from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CATALOG_NS, REPORTS_NS, VersionedCache
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.department import Department
from app.models.enums import StudentStatus
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.student import Student
from app.repositories.audit_repo import AuditRepository
from app.repositories.group_repo import GroupRepository
from app.repositories.student_repo import StudentRepository
from app.schemas.academics import (
    StudentCreateRequest,
    StudentResponse,
    StudentUpdateRequest,
)
from app.schemas.auth import SessionUser
from app.services.audit_service import AuditService
from app.services.auth_service import format_full_name
from app.services.common import (
    clean_optional_str,
    commit_or_conflict,
    delete_or_conflict,
    require_found,
)


def _student_response(
    student: Student, group: Group, spec: Specialty, dep: Department
) -> StudentResponse:
    return StudentResponse(
        id=student.id,
        record_book_number=student.record_book_number,
        last_name=student.last_name,
        first_name=student.first_name,
        middle_name=student.middle_name,
        full_name=format_full_name(
            student.last_name, student.first_name, student.middle_name
        ),
        group_id=group.id,
        group_name=group.name,
        specialty_id=spec.id,
        specialty_code=spec.code,
        specialty_name=spec.name,
        department_id=dep.id,
        department_name=dep.name,
        status=StudentStatus(student.status),
        created_at=student.created_at,
    )


class StudentService:
    """Управление контингентом студентов."""

    def __init__(
        self,
        session: AsyncSession,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.session = session
        self.cache = VersionedCache(redis_client)
        self.student_repo = StudentRepository(session)
        self.group_repo = GroupRepository(session)
        self.audit = AuditService(AuditRepository(session))

    async def list_students(
        self,
        *,
        group_id: int | None = None,
        specialty_id: int | None = None,
        department_id: int | None = None,
        status_filter: StudentStatus | None = None,
        search: str | None = None,
    ) -> list[StudentResponse]:
        rows = await self.student_repo.list_enriched(
            group_id=group_id,
            specialty_id=specialty_id,
            department_id=department_id,
            status=status_filter.value if status_filter else None,
            search=search,
        )
        return [_student_response(st, gr, sp, dp) for st, gr, sp, dp in rows]

    async def get_student(self, student_id: int) -> StudentResponse:
        row = require_found(
            await self.student_repo.get_enriched(student_id),
            "Студент не найден",
        )
        return _student_response(*row)

    async def create_student(
        self, body: StudentCreateRequest, actor: SessionUser
    ) -> StudentResponse:
        rb = body.record_book_number.strip()
        if await self.student_repo.get_by_record_book(rb) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Студент с зачёткой '{rb}' уже существует",
            )
        require_found(
            await self.group_repo.get_by_id(body.group_id),
            "Учебная группа не найдена",
        )

        student = Student(
            record_book_number=rb,
            last_name=body.last_name.strip(),
            first_name=body.first_name.strip(),
            middle_name=clean_optional_str(body.middle_name),
            group_id=body.group_id,
            status=body.status.value,
        )
        self.student_repo.add(student)
        await self.student_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="student",
            entity_id=student.id,
            details=f"{student.record_book_number} {student.last_name} {student.first_name}",
        )
        await commit_or_conflict(
            self.session, "Студент с таким номером зачётной книжки уже существует"
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)
        row = require_found(
            await self.student_repo.get_enriched(student.id),
            "Студент не найден",
        )
        return _student_response(*row)

    async def update_student(
        self, student_id: int, body: StudentUpdateRequest, actor: SessionUser
    ) -> StudentResponse:
        student = require_found(
            await self.student_repo.get_by_id(student_id),
            "Студент не найден",
        )
        if body.record_book_number is not None:
            rb = body.record_book_number.strip()
            existing = await self.student_repo.get_by_record_book(rb)
            if existing is not None and existing.id != student.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Студент с зачёткой '{rb}' уже существует",
                )
            student.record_book_number = rb
        if body.last_name is not None:
            student.last_name = body.last_name.strip()
        if body.first_name is not None:
            student.first_name = body.first_name.strip()
        if "middle_name" in body.model_fields_set:
            student.middle_name = clean_optional_str(body.middle_name)
        if body.group_id is not None:
            require_found(
                await self.group_repo.get_by_id(body.group_id),
                "Учебная группа не найдена",
            )
            student.group_id = body.group_id
        if body.status is not None:
            student.status = body.status.value

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="student",
            entity_id=student.id,
            details=f"{student.record_book_number} {student.last_name} {student.first_name}",
        )
        await commit_or_conflict(
            self.session, "Студент с таким номером зачётной книжки уже существует"
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)
        row = require_found(
            await self.student_repo.get_enriched(student.id),
            "Студент не найден",
        )
        return _student_response(*row)

    async def delete_student(self, student_id: int, actor: SessionUser) -> None:
        student = require_found(
            await self.student_repo.get_by_id(student_id),
            "Студент не найден",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="student",
            entity_id=student_id,
            details=f"{student.record_book_number} {student.last_name} {student.first_name}",
        )
        await delete_or_conflict(
            self.session,
            self.student_repo,
            student,
            "Нельзя удалить студента, у которого есть записи в зачётной книжке",
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)


def get_student_service(session: DbSession, redis: RedisClient) -> StudentService:
    return StudentService(session, redis_client=redis)


StudentSrv = Annotated[StudentService, Depends(get_student_service)]
