from __future__ import annotations

from datetime import date

from pydantic import BaseModel

from app.models.enums import ExamType, GradeValue, StudentStatus


class DashboardSummaryResponse(BaseModel):
    departments_count: int
    specialties_count: int
    groups_count: int
    active_students_count: int
    teachers_count: int
    disciplines_count: int
    debts_count: int
    average_gpa: float | None = None


class GradeAttemptInfo(BaseModel):
    id: int
    attempt: int
    grade: GradeValue
    grade_label: str
    exam_date: date
    teacher_id: int
    teacher_full_name: str


class GradebookEntryResponse(BaseModel):
    curriculum_item_id: int
    discipline_id: int
    discipline_code: str | None = None
    discipline_name: str
    semester: int
    exam_type: ExamType
    exam_type_label: str
    hours: int
    effective_grade: GradeValue | None = None
    effective_grade_label: str | None = None
    effective_exam_date: date | None = None
    effective_teacher_name: str | None = None
    effective_attempt: int | None = None
    is_debt: bool = False
    attempts: list[GradeAttemptInfo] = []


class GradebookSemesterResponse(BaseModel):
    semester: int
    items: list[GradebookEntryResponse]


class StudentGradebookReportResponse(BaseModel):
    student_id: int
    record_book_number: str
    full_name: str
    status: StudentStatus
    status_label: str
    group_id: int
    group_name: str
    admission_year: int
    specialty_code: str
    specialty_name: str
    department_name: str
    average_gpa: float | None = None
    passed_count: int
    total_curriculum_count: int
    debts_count: int
    semesters: list[GradebookSemesterResponse]


class ExamSheetRowResponse(BaseModel):
    student_id: int
    record_book_number: str
    full_name: str
    grade: GradeValue | None = None
    grade_label: str
    exam_date: date | None = None
    teacher_full_name: str | None = None
    attempt: int | None = None


class ExamSheetReportResponse(BaseModel):
    group_id: int
    group_name: str
    specialty_code: str
    specialty_name: str
    department_name: str
    curriculum_item_id: int
    discipline_name: str
    semester: int
    exam_type: ExamType
    exam_type_label: str
    hours: int
    rows: list[ExamSheetRowResponse]
    average_gpa: float | None = None
    stats: dict[str, int]


class GroupSummaryColumn(BaseModel):
    curriculum_item_id: int
    discipline_name: str
    semester: int
    exam_type: ExamType
    exam_type_label: str


class GroupSummaryRow(BaseModel):
    student_id: int
    record_book_number: str
    full_name: str
    grades: dict[int, GradeValue | None]
    grade_labels: dict[int, str]
    average_gpa: float | None = None
    debts_count: int


class GroupSummaryReportResponse(BaseModel):
    group_id: int
    group_name: str
    specialty_code: str
    specialty_name: str
    department_name: str
    semester: int | None = None
    columns: list[GroupSummaryColumn]
    rows: list[GroupSummaryRow]
    average_gpa: float | None = None
    pass_rate_percent: float | None = None
    quality_rate_percent: float | None = None


class DebtRecordResponse(BaseModel):
    student_id: int
    record_book_number: str
    student_full_name: str
    group_id: int
    group_name: str
    specialty_code: str
    department_name: str
    curriculum_item_id: int
    semester: int
    discipline_name: str
    exam_type: ExamType
    exam_type_label: str
    reason: str
    last_grade: GradeValue | None = None
    last_grade_label: str
    last_exam_date: date | None = None
    attempts_count: int = 0


class DebtsReportResponse(BaseModel):
    total_debts: int
    affected_students_count: int
    items: list[DebtRecordResponse]


class SpecialtySummaryRow(BaseModel):
    specialty_id: int
    specialty_code: str
    specialty_name: str
    department_id: int
    department_name: str
    groups_count: int
    active_students_count: int
    total_grade_records: int
    average_gpa: float | None = None
    pass_rate_percent: float | None = None
    quality_rate_percent: float | None = None
    debts_count: int


class DepartmentsSummaryReportResponse(BaseModel):
    semester: int | None = None
    items: list[SpecialtySummaryRow]
