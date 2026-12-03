from __future__ import annotations

from typing import TypeVar

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository

T = TypeVar("T")


def clean_optional_str(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def require_found(instance: T | None, detail: str) -> T:
    if instance is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
        )
    return instance


async def commit_or_conflict(session: AsyncSession, conflict_detail: str) -> None:
    try:
        await session.commit()
    except IntegrityError as err:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_detail,
        ) from err


async def delete_or_conflict(
    session: AsyncSession,
    repo: BaseRepository[T],
    instance: T,
    conflict_detail: str,
) -> None:
    try:
        await repo.delete(instance)
        await session.commit()
    except IntegrityError as err:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=conflict_detail,
        ) from err
