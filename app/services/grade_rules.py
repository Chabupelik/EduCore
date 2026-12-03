from __future__ import annotations

from collections.abc import Sequence

from fastapi import HTTPException, status

from app.models.enums import ExamType, GradeValue, StudentStatus
from app.models.grade_record import GradeRecord

EXAM_GRADES: frozenset[GradeValue] = frozenset(
    {
        GradeValue.five,
        GradeValue.four,
        GradeValue.three,
        GradeValue.two,
        GradeValue.absent,
    }
)

CREDIT_GRADES: frozenset[GradeValue] = frozenset(
    {
        GradeValue.passed,
        GradeValue.failed,
        GradeValue.absent,
    }
)

NUMERIC_GRADE_MAP: dict[str, int] = {
    GradeValue.five.value: 5,
    GradeValue.four.value: 4,
    GradeValue.three.value: 3,
    GradeValue.two.value: 2,
}

PASSING_GRADES: frozenset[str] = frozenset(
    {
        GradeValue.five.value,
        GradeValue.four.value,
        GradeValue.three.value,
        GradeValue.passed.value,
    }
)

DEBT_GRADES: frozenset[str] = frozenset(
    {
        GradeValue.two.value,
        GradeValue.failed.value,
        GradeValue.absent.value,
    }
)

EXAM_TYPE_LABELS: dict[str, str] = {
    ExamType.exam.value: "Экзамен",
    ExamType.credit.value: "Зачёт",
    ExamType.diff_credit.value: "Диф. зачёт",
}

GRADE_LABELS: dict[str, str] = {
    GradeValue.five.value: "5 (отлично)",
    GradeValue.four.value: "4 (хорошо)",
    GradeValue.three.value: "3 (удовл.)",
    GradeValue.two.value: "2 (неуд.)",
    GradeValue.passed.value: "Зачтено",
    GradeValue.failed.value: "Не зачтено",
    GradeValue.absent.value: "Неявка",
}

STUDENT_STATUS_LABELS: dict[str, str] = {
    StudentStatus.active.value: "Обучается",
    StudentStatus.academic_leave.value: "Академ. отпуск",
    StudentStatus.expelled.value: "Отчислен",
    StudentStatus.graduated.value: "Выпускник",
}


def allowed_grades_for_exam_type(exam_type: str) -> frozenset[GradeValue]:
    if exam_type == ExamType.credit.value:
        return CREDIT_GRADES
    return EXAM_GRADES


def validate_grade_for_exam_type(exam_type: str, grade: GradeValue) -> None:
    allowed = allowed_grades_for_exam_type(exam_type)
    if grade not in allowed:
        exam_label = EXAM_TYPE_LABELS.get(exam_type, exam_type)
        allowed_labels = ", ".join(
            GRADE_LABELS[g.value] for g in sorted(allowed, key=lambda x: x.value)
        )
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                f"Оценка '{GRADE_LABELS.get(grade.value, grade.value)}' недопустима для типа "
                f"контроля '{exam_label}'. Допустимые значения: {allowed_labels}."
            ),
        )


def select_effective_record(records: Sequence[GradeRecord]) -> GradeRecord | None:
    """Выбор актуальной (последней по попытке) записи по дисциплине."""
    if not records:
        return None
    return max(records, key=lambda r: (r.attempt, r.exam_date, r.id))
