from __future__ import annotations

from datetime import date, datetime

import sqlalchemy as sa
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import GradeValue


class GradeRecord(Base):
    """Запись зачётной книжки / экзаменационной ведомости (с учётом пересдач)."""

    __tablename__ = "grade_records"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "curriculum_item_id",
            "attempt",
            name="uq_grade_student_item_attempt",
        ),
        CheckConstraint("attempt >= 1", name="ck_grade_records_attempt"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    curriculum_item_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("curriculum_items.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    teacher_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("teachers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    grade: Mapped[str] = mapped_column(
        sa.Enum(
            GradeValue,
            name="grade_value",
            native_enum=False,
            length=20,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    exam_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    attempt: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=1, server_default="1"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
