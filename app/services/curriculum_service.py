from __future__ import annotations

from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import CATALOG_NS, REPORTS_NS, VersionedCache
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.curriculum import CurriculumItem
from app.models.discipline import Discipline
from app.models.enums import ExamType
from app.models.specialty import Specialty
from app.repositories.audit_repo import AuditRepository
from app.repositories.curriculum_repo import CurriculumRepository
from app.repositories.discipline_repo import DisciplineRepository
from app.repositories.specialty_repo import SpecialtyRepository
from app.schemas.academics import (
    CurriculumCreateRequest,
    CurriculumResponse,
    CurriculumUpdateRequest,
)
from app.schemas.auth import SessionUser
from app.services.audit_service import AuditService
from app.services.common import commit_or_conflict, delete_or_conflict, require_found


def _curriculum_response(
    item: CurriculumItem, spec: Specialty, disc: Discipline
) -> CurriculumResponse:
    return CurriculumResponse(
        id=item.id,
        specialty_id=spec.id,
        specialty_code=spec.code,
        specialty_name=spec.name,
        discipline_id=disc.id,
        discipline_code=disc.code,
        discipline_name=disc.name,
        semester=item.semester,
        exam_type=ExamType(item.exam_type),
        hours=item.hours,
        created_at=item.created_at,
    )


_CURRICULUM_LIST_ADAPTER = TypeAdapter(list[CurriculumResponse])


class CurriculumService:
    """Управление учебными планами специальностей."""

    def __init__(
        self,
        session: AsyncSession,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.session = session
        self.cache = VersionedCache(redis_client)
        self.curriculum_repo = CurriculumRepository(session)
        self.specialty_repo = SpecialtyRepository(session)
        self.discipline_repo = DisciplineRepository(session)
        self.audit = AuditService(AuditRepository(session))

    async def list_items(
        self,
        *,
        specialty_id: int | None = None,
        discipline_id: int | None = None,
        semester: int | None = None,
    ) -> list[CurriculumResponse]:
        async def _compute() -> list[CurriculumResponse]:
            rows = await self.curriculum_repo.list_enriched(
                specialty_id=specialty_id,
                discipline_id=discipline_id,
                semester=semester,
            )
            return [_curriculum_response(item, spec, disc) for item, spec, disc in rows]

        return await self.cache.get_or_compute(
            namespace=CATALOG_NS,
            subkey=f"curriculum:sp={specialty_id}:disc={discipline_id}:sem={semester}",
            ttl_seconds=300,
            adapter=_CURRICULUM_LIST_ADAPTER,
            compute=_compute,
        )

    async def create_item(
        self, body: CurriculumCreateRequest, actor: SessionUser
    ) -> CurriculumResponse:
        spec = require_found(
            await self.specialty_repo.get_by_id(body.specialty_id),
            "Специальность не найдена",
        )
        disc = require_found(
            await self.discipline_repo.get_by_id(body.discipline_id),
            "Дисциплина не найдена",
        )
        existing = await self.curriculum_repo.get_by_key(
            body.specialty_id, body.discipline_id, body.semester
        )
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Эта дисциплина уже добавлена в учебный план данного семестра",
            )

        item = CurriculumItem(
            specialty_id=body.specialty_id,
            discipline_id=body.discipline_id,
            semester=body.semester,
            exam_type=body.exam_type.value,
            hours=body.hours,
        )
        self.curriculum_repo.add(item)
        await self.curriculum_repo.flush()
        self.audit.record(
            actor=actor,
            action="create",
            entity_type="curriculum_item",
            entity_id=item.id,
            details=f"{spec.code} сем.{item.semester}: {disc.name} ({item.exam_type})",
        )
        await commit_or_conflict(
            self.session,
            "Запись учебного плана для этой специальности, дисциплины и семестра уже существует",
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)
        row = require_found(
            await self.curriculum_repo.get_enriched(item.id),
            "Запись учебного плана не найдена",
        )
        return _curriculum_response(*row)

    async def update_item(
        self, item_id: int, body: CurriculumUpdateRequest, actor: SessionUser
    ) -> CurriculumResponse:
        item = require_found(
            await self.curriculum_repo.get_by_id(item_id),
            "Запись учебного плана не найдена",
        )
        next_spec = (
            body.specialty_id if body.specialty_id is not None else item.specialty_id
        )
        next_disc = (
            body.discipline_id if body.discipline_id is not None else item.discipline_id
        )
        next_sem = body.semester if body.semester is not None else item.semester

        if body.specialty_id is not None:
            require_found(
                await self.specialty_repo.get_by_id(body.specialty_id),
                "Специальность не найдена",
            )
        if body.discipline_id is not None:
            require_found(
                await self.discipline_repo.get_by_id(body.discipline_id),
                "Дисциплина не найдена",
            )

        existing = await self.curriculum_repo.get_by_key(next_spec, next_disc, next_sem)
        if existing is not None and existing.id != item.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Эта дисциплина уже добавлена в учебный план данного семестра",
            )

        item.specialty_id = next_spec
        item.discipline_id = next_disc
        item.semester = next_sem
        if body.exam_type is not None:
            item.exam_type = body.exam_type.value
        if body.hours is not None:
            item.hours = body.hours

        self.audit.record(
            actor=actor,
            action="update",
            entity_type="curriculum_item",
            entity_id=item.id,
            details=f"spec={item.specialty_id}, disc={item.discipline_id}, sem={item.semester}",
        )
        await commit_or_conflict(
            self.session,
            "Запись учебного плана для этой специальности, дисциплины и семестра уже существует",
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)
        row = require_found(
            await self.curriculum_repo.get_enriched(item.id),
            "Запись учебного плана не найдена",
        )
        return _curriculum_response(*row)

    async def delete_item(self, item_id: int, actor: SessionUser) -> None:
        item = require_found(
            await self.curriculum_repo.get_by_id(item_id),
            "Запись учебного плана не найдена",
        )
        self.audit.record(
            actor=actor,
            action="delete",
            entity_type="curriculum_item",
            entity_id=item_id,
            details=f"spec={item.specialty_id}, disc={item.discipline_id}, sem={item.semester}",
        )
        await delete_or_conflict(
            self.session,
            self.curriculum_repo,
            item,
            "Нельзя удалить пункт учебного плана, по которому выставлены оценки",
        )
        await self.cache.invalidate(CATALOG_NS, REPORTS_NS)


def get_curriculum_service(session: DbSession, redis: RedisClient) -> CurriculumService:
    return CurriculumService(session, redis_client=redis)


CurriculumSrv = Annotated[CurriculumService, Depends(get_curriculum_service)]
