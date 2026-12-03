from __future__ import annotations

from sqlalchemy import or_, select

from app.models.teacher import Teacher
from app.repositories.base import BaseRepository


class TeacherRepository(BaseRepository[Teacher]):
    model = Teacher

    async def list_all(self, search: str | None = None) -> list[Teacher]:
        stmt = select(Teacher).order_by(
            Teacher.last_name, Teacher.first_name, Teacher.middle_name, Teacher.id
        )
        if search:
            term = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Teacher.last_name.ilike(term),
                    Teacher.first_name.ilike(term),
                    Teacher.middle_name.ilike(term),
                    Teacher.position.ilike(term),
                )
            )
        return list((await self.session.execute(stmt)).scalars().all())
