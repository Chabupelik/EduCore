from __future__ import annotations

from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CATALOG_NS, REPORTS_NS, VersionedCache
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.department import Department
from app.models.discipline import Discipline
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.teacher import Teacher
from app.repositories.audit_repo import AuditRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.discipline_repo import DisciplineRepository
from app.repositories.group_repo import GroupRepository
from app.repositories.specialty_repo import SpecialtyRepository
from app.repositories.teacher_repo import TeacherRepository
from app.schemas.academics import (
    DepartmentCreateRequest,
    DepartmentResponse,
    DepartmentUpdateRequest,
    DisciplineCreateRequest,
    DisciplineResponse,
    DisciplineUpdateRequest,
    GroupCreateRequest,
    GroupResponse,
    GroupUpdateRequest,
    SpecialtyCreateRequest,
    SpecialtyResponse,
    SpecialtyUpdateRequest,
    TeacherCreateRequest,
    TeacherResponse,
    TeacherUpdateRequest,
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


def _department_response(dep: Department) -> DepartmentResponse:
    return DepartmentResponse(
        id=dep.id,
        name=dep.name,
        short_name=dep.short_name,
        created_at=dep.created_at,
    )


def _specialty_response(spec: Specialty, department_name: str) -> SpecialtyResponse:
    return SpecialtyResponse(
        id=spec.id,
        code=spec.code,
        name=spec.name,
        department_id=spec.department_id,
        department_name=department_name,
        created_at=spec.created_at,
    )


def _group_response(
    group: Group,
    spec: Specialty,
    dep: Department,
    students_count: int,
) -> GroupResponse:
    return GroupResponse(
        id=group.id,
        name=group.name,
        specialty_id=group.specialty_id,
        specialty_code=spec.code,
        specialty_name=spec.name,
        department_id=dep.id,
        department_name=dep.name,
        admission_year=group.admission_year,
        students_count=students_count,
        created_at=group.created_at,
    )


def _teacher_response(teacher: Teacher) -> TeacherResponse:
    return TeacherResponse(
        id=teacher.id,
        last_name=teacher.last_name,
        first_name=teacher.first_name,
        middle_name=teacher.middle_name,
        full_name=format_full_name(
            teacher.last_name, teacher.first_name, teacher.middle_name
        ),
        position=teacher.position,
        created_at=teacher.created_at,
    )


def _discipline_response(disc: Discipline) -> DisciplineResponse:
    return DisciplineResponse(
        id=disc.id,
        code=disc.code,
        name=disc.name,
        created_at=disc.created_at,
    )


_DEP_LIST_ADAPTER = TypeAdapter(list[DepartmentResponse])
_SPEC_LIST_ADAPTER = TypeAdapter(list[SpecialtyResponse])
_GRP_LIST_ADAPTER = TypeAdapter(list[GroupResponse])
_TCH_LIST_ADAPTER = TypeAdapter(list[TeacherResponse])
_DISC_LIST_ADAPTER = TypeAdapter(list[DisciplineResponse])


class CatalogService:
    """Управление справочниками: отделения, специальности, группы, преподаватели, дисциплины."""

    def __init__(
        self,
        session: AsyncSession,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.session = session
        self.cache = VersionedCache(redis_client)
        self.department_repo = DepartmentRepository(session)
        self.specialty_repo = SpecialtyRepository(session)
        self.group_repo = GroupRepository(session)
        self.teacher_repo = TeacherRepository(session)
        self.discipline_repo = DisciplineRepository(session)
        self.audit = AuditService(AuditRepository(session))

    async def _invalidate_catalog(self) -> None:
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)

    # ── Отделения ──────────────────────────────────────────────────────────

    async def list_departments(self) -> list[DepartmentResponse]:
        async def _compute() -> list[DepartmentResponse]:
            return [
                _department_response(d) for d in await self.department_repo.list_all()
            ]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey="departments",
            ttl_seconds=300,
            adapter=_DEP_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_department(
        self, body: DepartmentCreateRequest, actor: SessionUser
    ) -> DepartmentResponse:
        name = body.name.strip()
        if await self.department_repo.get_by_name(name) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Отделение '{name}' уже существует",
            )
        dep = Department(
            name=name,
            short_name=clean_optional_str(body.short_name),
        )
        self.department_repo.add(dep)
        await self.department_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="department",
            entity_id=dep.id,
            details=dep.name,
        )
        await commit_or_conflict(
            self.session, "Отделение с таким названием уже существует"
        )
        await self._invalidate_catalog()
        await self.department_repo.refresh(dep)
        return _department_response(dep)

    async def update_department(
        self, department_id: int, body: DepartmentUpdateRequest, actor: SessionUser
    ) -> DepartmentResponse:
        dep = require_found(
            await self.department_repo.get_by_id(department_id),
            "Отделение не найдено",
        )
        if body.name is not None:
            name = body.name.strip()
            existing = await self.department_repo.get_by_name(name)
            if existing is not None and existing.id != dep.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Отделение '{name}' уже существует",
                )
            dep.name = name
        if "short_name" in body.model_fields_set:
            dep.short_name = clean_optional_str(body.short_name)

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="department",
            entity_id=dep.id,
            details=dep.name,
        )
        await commit_or_conflict(
            self.session, "Отделение с таким названием уже существует"
        )
        await self._invalidate_catalog()
        await self.department_repo.refresh(dep)
        return _department_response(dep)

    async def delete_department(self, department_id: int, actor: SessionUser) -> None:
        dep = require_found(
            await self.department_repo.get_by_id(department_id),
            "Отделение не найдено",
        )
        name = dep.name
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="department",
            entity_id=department_id,
            details=name,
        )
        await delete_or_conflict(
            self.session,
            self.department_repo,
            dep,
            "Нельзя удалить отделение, к которому привязаны специальности",
        )
        await self._invalidate_catalog()

    # ── Специальности ──────────────────────────────────────────────────────

    async def list_specialties(
        self, department_id: int | None = None
    ) -> list[SpecialtyResponse]:
        async def _compute() -> list[SpecialtyResponse]:
            rows = await self.specialty_repo.list_with_departments(department_id)
            return [_specialty_response(spec, dep_name) for spec, dep_name in rows]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey=f"specialties:dep={department_id}",
            ttl_seconds=300,
            adapter=_SPEC_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_specialty(
        self, body: SpecialtyCreateRequest, actor: SessionUser
    ) -> SpecialtyResponse:
        code = body.code.strip()
        if await self.specialty_repo.get_by_code(code) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Специальность с кодом '{code}' уже существует",
            )
        dep = require_found(
            await self.department_repo.get_by_id(body.department_id),
            "Отделение не найдено",
        )
        spec = Specialty(
            code=code,
            name=body.name.strip(),
            department_id=dep.id,
        )
        self.specialty_repo.add(spec)
        await self.specialty_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="specialty",
            entity_id=spec.id,
            details=f"{spec.code} {spec.name}",
        )
        await commit_or_conflict(
            self.session, "Специальность с таким кодом уже существует"
        )
        await self._invalidate_catalog()
        await self.specialty_repo.refresh(spec)
        return _specialty_response(spec, dep.name)

    async def update_specialty(
        self, specialty_id: int, body: SpecialtyUpdateRequest, actor: SessionUser
    ) -> SpecialtyResponse:
        spec = require_found(
            await self.specialty_repo.get_by_id(specialty_id),
            "Специальность не найдена",
        )
        if body.code is not None:
            code = body.code.strip()
            existing = await self.specialty_repo.get_by_code(code)
            if existing is not None and existing.id != spec.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Специальность с кодом '{code}' уже существует",
                )
            spec.code = code
        if body.name is not None:
            spec.name = body.name.strip()
        if body.department_id is not None:
            require_found(
                await self.department_repo.get_by_id(body.department_id),
                "Отделение не найдено",
            )
            spec.department_id = body.department_id

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="specialty",
            entity_id=spec.id,
            details=f"{spec.code} {spec.name}",
        )
        await commit_or_conflict(
            self.session, "Специальность с таким кодом уже существует"
        )
        await self._invalidate_catalog()
        enriched = require_found(
            await self.specialty_repo.get_with_department(spec.id),
            "Специальность не найдена",
        )
        return _specialty_response(enriched[0], enriched[1])

    async def delete_specialty(self, specialty_id: int, actor: SessionUser) -> None:
        spec = require_found(
            await self.specialty_repo.get_by_id(specialty_id),
            "Специальность не найдена",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="specialty",
            entity_id=specialty_id,
            details=f"{spec.code} {spec.name}",
        )
        await delete_or_conflict(
            self.session,
            self.specialty_repo,
            spec,
            "Нельзя удалить специальность: к ней привязаны группы или учебный план",
        )
        await self._invalidate_catalog()

    # ── Группы ─────────────────────────────────────────────────────────────

    async def list_groups(
        self,
        *,
        specialty_id: int | None = None,
        department_id: int | None = None,
    ) -> list[GroupResponse]:
        async def _compute() -> list[GroupResponse]:
            rows = await self.group_repo.list_enriched(
                specialty_id=specialty_id,
                department_id=department_id,
            )
            return [_group_response(g, s, d, cnt) for g, s, d, cnt in rows]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey=f"groups:sp={specialty_id}:dep={department_id}",
            ttl_seconds=120,
            adapter=_GRP_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_group(
        self, body: GroupCreateRequest, actor: SessionUser
    ) -> GroupResponse:
        name = body.name.strip()
        if await self.group_repo.get_by_name(name) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Группа '{name}' уже существует",
            )
        require_found(
            await self.specialty_repo.get_by_id(body.specialty_id),
            "Специальность не найдена",
        )
        group = Group(
            name=name,
            specialty_id=body.specialty_id,
            admission_year=body.admission_year,
        )
        self.group_repo.add(group)
        await self.group_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="group",
            entity_id=group.id,
            details=f"{group.name} ({group.admission_year})",
        )
        await commit_or_conflict(self.session, "Группа с таким номером уже существует")
        await self._invalidate_catalog()
        enriched = require_found(
            await self.group_repo.get_enriched(group.id),
            "Группа не найдена",
        )
        return _group_response(*enriched)

    async def update_group(
        self, group_id: int, body: GroupUpdateRequest, actor: SessionUser
    ) -> GroupResponse:
        group = require_found(
            await self.group_repo.get_by_id(group_id),
            "Группа не найдена",
        )
        if body.name is not None:
            name = body.name.strip()
            existing = await self.group_repo.get_by_name(name)
            if existing is not None and existing.id != group.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Группа '{name}' уже существует",
                )
            group.name = name
        if body.specialty_id is not None:
            require_found(
                await self.specialty_repo.get_by_id(body.specialty_id),
                "Специальность не найдена",
            )
            group.specialty_id = body.specialty_id
        if body.admission_year is not None:
            group.admission_year = body.admission_year

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="group",
            entity_id=group.id,
            details=f"{group.name} ({group.admission_year})",
        )
        await commit_or_conflict(self.session, "Группа с таким номером уже существует")
        await self._invalidate_catalog()
        enriched = require_found(
            await self.group_repo.get_enriched(group.id),
            "Группа не найдена",
        )
        return _group_response(*enriched)

    async def delete_group(self, group_id: int, actor: SessionUser) -> None:
        group = require_found(
            await self.group_repo.get_by_id(group_id),
            "Группа не найдена",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="group",
            entity_id=group_id,
            details=group.name,
        )
        await delete_or_conflict(
            self.session,
            self.group_repo,
            group,
            "Нельзя удалить группу, в которой числятся студенты",
        )
        await self._invalidate_catalog()

    # ── Преподаватели ──────────────────────────────────────────────────────

    async def list_teachers(self, search: str | None = None) -> list[TeacherResponse]:
        normalized = clean_optional_str(search)
        if normalized is not None:
            return [
                _teacher_response(t)
                for t in await self.teacher_repo.list_all(search=normalized)
            ]

        async def _compute() -> list[TeacherResponse]:
            return [_teacher_response(t) for t in await self.teacher_repo.list_all()]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey="teachers:all",
            ttl_seconds=300,
            adapter=_TCH_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_teacher(
        self, body: TeacherCreateRequest, actor: SessionUser
    ) -> TeacherResponse:
        teacher = Teacher(
            last_name=body.last_name.strip(),
            first_name=body.first_name.strip(),
            middle_name=clean_optional_str(body.middle_name),
            position=clean_optional_str(body.position),
        )
        self.teacher_repo.add(teacher)
        await self.teacher_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="teacher",
            entity_id=teacher.id,
            details=format_full_name(
                teacher.last_name, teacher.first_name, teacher.middle_name
            ),
        )
        await self.session.commit()
        await self._invalidate_catalog()
        await self.teacher_repo.refresh(teacher)
        return _teacher_response(teacher)

    async def update_teacher(
        self, teacher_id: int, body: TeacherUpdateRequest, actor: SessionUser
    ) -> TeacherResponse:
        teacher = require_found(
            await self.teacher_repo.get_by_id(teacher_id),
            "Преподаватель не найден",
        )
        if body.last_name is not None:
            teacher.last_name = body.last_name.strip()
        if body.first_name is not None:
            teacher.first_name = body.first_name.strip()
        if "middle_name" in body.model_fields_set:
            teacher.middle_name = clean_optional_str(body.middle_name)
        if "position" in body.model_fields_set:
            teacher.position = clean_optional_str(body.position)

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="teacher",
            entity_id=teacher.id,
            details=format_full_name(
                teacher.last_name, teacher.first_name, teacher.middle_name
            ),
        )
        await self.session.commit()
        await self._invalidate_catalog()
        await self.teacher_repo.refresh(teacher)
        return _teacher_response(teacher)

    async def delete_teacher(self, teacher_id: int, actor: SessionUser) -> None:
        teacher = require_found(
            await self.teacher_repo.get_by_id(teacher_id),
            "Преподаватель не найден",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="teacher",
            entity_id=teacher_id,
            details=format_full_name(
                teacher.last_name, teacher.first_name, teacher.middle_name
            ),
        )
        await delete_or_conflict(
            self.session,
            self.teacher_repo,
            teacher,
            "Нельзя удалить преподавателя, указанного в экзаменационных записях",
        )
        await self._invalidate_catalog()

    # ── Дисциплины ─────────────────────────────────────────────────────────

    async def list_disciplines(
        self, search: str | None = None
    ) -> list[DisciplineResponse]:
        normalized = clean_optional_str(search)
        if normalized is not None:
            return [
                _discipline_response(d)
                for d in await self.discipline_repo.list_all(search=normalized)
            ]

        async def _compute() -> list[DisciplineResponse]:
            return [
                _discipline_response(d) for d in await self.discipline_repo.list_all()
            ]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey="disciplines:all",
            ttl_seconds=300,
            adapter=_DISC_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_discipline(
        self, body: DisciplineCreateRequest, actor: SessionUser
    ) -> DisciplineResponse:
        name = body.name.strip()
        code = clean_optional_str(body.code)
        if await self.discipline_repo.get_by_name(name) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Дисциплина '{name}' уже существует",
            )
        if (
            code is not None
            and await self.discipline_repo.get_by_code(code) is not None
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Дисциплина с кодом '{code}' уже существует",
            )
        disc = Discipline(code=code, name=name)
        self.discipline_repo.add(disc)
        await self.discipline_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="discipline",
            entity_id=disc.id,
            details=disc.name,
        )
        await commit_or_conflict(
            self.session, "Дисциплина с таким названием или кодом уже существует"
        )
        await self._invalidate_catalog()
        await self.discipline_repo.refresh(disc)
        return _discipline_response(disc)

    async def update_discipline(
        self, discipline_id: int, body: DisciplineUpdateRequest, actor: SessionUser
    ) -> DisciplineResponse:
        disc = require_found(
            await self.discipline_repo.get_by_id(discipline_id),
            "Дисциплина не найдена",
        )
        if body.name is not None:
            name = body.name.strip()
            existing = await self.discipline_repo.get_by_name(name)
            if existing is not None and existing.id != disc.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Дисциплина '{name}' уже существует",
                )
            disc.name = name
        if "code" in body.model_fields_set:
            code = clean_optional_str(body.code)
            if code is not None:
                existing_code = await self.discipline_repo.get_by_code(code)
                if existing_code is not None and existing_code.id != disc.id:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Дисциплина с кодом '{code}' уже существует",
                    )
            disc.code = code

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="discipline",
            entity_id=disc.id,
            details=disc.name,
        )
        await commit_or_conflict(
            self.session, "Дисциплина с таким названием или кодом уже существует"
        )
        await self._invalidate_catalog()
        await self.discipline_repo.refresh(disc)
        return _discipline_response(disc)

    async def delete_discipline(self, discipline_id: int, actor: SessionUser) -> None:
        disc = require_found(
            await self.discipline_repo.get_by_id(discipline_id),
            "Дисциплина не найдена",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="discipline",
            entity_id=discipline_id,
            details=disc.name,
        )
        await delete_or_conflict(
            self.session,
            self.discipline_repo,
            disc,
            "Нельзя удалить дисциплину, включённую в учебный план",
        )
        await self._invalidate_catalog()


def get_catalog_service(session: DbSession, redis: RedisClient) -> CatalogService:
    return CatalogService(session, redis_client=redis)


CatalogSrv = Annotated[CatalogService, Depends(get_catalog_service)]
