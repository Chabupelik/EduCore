from __future__ import annotations

from datetime import datetime

import sqlalchemy as sa
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import ExamType


class CurriculumItem(Base):
    """Элемент учебного плана: дисциплина специальности в конкретном семестре."""

    __tablename__ = "curriculum_items"
    __table_args__ = (
        UniqueConstraint(
            "specialty_id",
            "discipline_id",
            "semester",
            name="uq_curriculum_spec_disc_sem",
        ),
        CheckConstraint(
            "semester >= 1 AND semester <= 12", name="ck_curriculum_semester"
        ),
        CheckConstraint("hours > 0", name="ck_curriculum_hours"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    specialty_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("specialties.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    discipline_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("disciplines.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    semester: Mapped[int] = mapped_column(SmallInteger, nullable=False, index=True)
    exam_type: Mapped[str] = mapped_column(
        sa.Enum(
            ExamType,
            name="exam_type",
            native_enum=False,
            length=20,
            values_callable=lambda obj: [e.value for e in obj],
        ),
        nullable=False,
    )
    hours: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=36)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
