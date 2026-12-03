from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.enums import ExamType, GradeValue


class GradeCreateRequest(BaseModel):
    student_id: int = Field(..., ge=1)
    curriculum_item_id: int = Field(..., ge=1)
    teacher_id: int = Field(..., ge=1)
    grade: GradeValue
    exam_date: date
    attempt: int | None = Field(default=None, ge=1, le=20)


class GradeUpdateRequest(BaseModel):
    teacher_id: int | None = Field(default=None, ge=1)
    grade: GradeValue | None = None
    exam_date: date | None = None
    attempt: int | None = Field(default=None, ge=1, le=20)


class GradeRecordResponse(BaseModel):
    id: int
    student_id: int
    student_full_name: str
    record_book_number: str
    group_id: int
    group_name: str
    curriculum_item_id: int
    discipline_id: int
    discipline_name: str
    semester: int
    exam_type: ExamType
    teacher_id: int
    teacher_full_name: str
    grade: GradeValue
    grade_label: str
    exam_date: date
    attempt: int
    created_at: datetime


class BatchSheetEntryRequest(BaseModel):
    student_id: int = Field(..., ge=1)
    grade: GradeValue
    attempt: int = Field(default=1, ge=1, le=20)


class BatchSheetRequest(BaseModel):
    group_id: int = Field(..., ge=1)
    curriculum_item_id: int = Field(..., ge=1)
    teacher_id: int = Field(..., ge=1)
    exam_date: date
    entries: list[BatchSheetEntryRequest] = Field(..., min_length=1)


class SheetStudentContext(BaseModel):
    student_id: int
    record_book_number: str
    full_name: str
    status: str
    latest_record_id: int | None = None
    latest_grade: GradeValue | None = None
    latest_exam_date: date | None = None
    latest_teacher_id: int | None = None
    latest_attempt: int = 0
    attempts_count: int = 0


class GroupSheetContextResponse(BaseModel):
    group_id: int
    group_name: str
    curriculum_item_id: int
    discipline_name: str
    semester: int
    exam_type: ExamType
    students: list[SheetStudentContext]
