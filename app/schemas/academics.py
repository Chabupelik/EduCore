from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import ExamType, StudentStatus


class DepartmentCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    short_name: str | None = Field(default=None, max_length=50)


class DepartmentUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    short_name: str | None = Field(default=None, max_length=50)


class DepartmentResponse(BaseModel):
    id: int
    name: str
    short_name: str | None = None
    created_at: datetime


class SpecialtyCreateRequest(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=255)
    department_id: int = Field(..., ge=1)


class SpecialtyUpdateRequest(BaseModel):
    code: str | None = Field(default=None, min_length=2, max_length=30)
    name: str | None = Field(default=None, min_length=2, max_length=255)
    department_id: int | None = Field(default=None, ge=1)


class SpecialtyResponse(BaseModel):
    id: int
    code: str
    name: str
    department_id: int
    department_name: str
    created_at: datetime


class GroupCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    specialty_id: int = Field(..., ge=1)
    admission_year: int = Field(..., ge=1990, le=2100)


class GroupUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    specialty_id: int | None = Field(default=None, ge=1)
    admission_year: int | None = Field(default=None, ge=1990, le=2100)


class GroupResponse(BaseModel):
    id: int
    name: str
    specialty_id: int
    specialty_code: str
    specialty_name: str
    department_id: int
    department_name: str
    admission_year: int
    students_count: int
    created_at: datetime


class StudentCreateRequest(BaseModel):
    record_book_number: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    group_id: int = Field(..., ge=1)
    status: StudentStatus = StudentStatus.active


class StudentUpdateRequest(BaseModel):
    record_book_number: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    group_id: int | None = Field(default=None, ge=1)
    status: StudentStatus | None = None


class StudentResponse(BaseModel):
    id: int
    record_book_number: str
    last_name: str
    first_name: str
    middle_name: str | None = None
    full_name: str
    group_id: int
    group_name: str
    specialty_id: int
    specialty_code: str
    specialty_name: str
    department_id: int
    department_name: str
    status: StudentStatus
    created_at: datetime


class TeacherCreateRequest(BaseModel):
    last_name: str = Field(..., min_length=1, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    position: str | None = Field(default=None, max_length=150)


class TeacherUpdateRequest(BaseModel):
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    position: str | None = Field(default=None, max_length=150)


class TeacherResponse(BaseModel):
    id: int
    last_name: str
    first_name: str
    middle_name: str | None = None
    full_name: str
    position: str | None = None
    created_at: datetime


class DisciplineCreateRequest(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    name: str = Field(..., min_length=2, max_length=255)


class DisciplineUpdateRequest(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    name: str | None = Field(default=None, min_length=2, max_length=255)


class DisciplineResponse(BaseModel):
    id: int
    code: str | None = None
    name: str
    created_at: datetime


class CurriculumCreateRequest(BaseModel):
    specialty_id: int = Field(..., ge=1)
    discipline_id: int = Field(..., ge=1)
    semester: int = Field(..., ge=1, le=12)
    exam_type: ExamType
    hours: int = Field(default=36, ge=1, le=2000)


class CurriculumUpdateRequest(BaseModel):
    specialty_id: int | None = Field(default=None, ge=1)
    discipline_id: int | None = Field(default=None, ge=1)
    semester: int | None = Field(default=None, ge=1, le=12)
    exam_type: ExamType | None = None
    hours: int | None = Field(default=None, ge=1, le=2000)


class CurriculumResponse(BaseModel):
    id: int
    specialty_id: int
    specialty_code: str
    specialty_name: str
    discipline_id: int
    discipline_code: str | None = None
    discipline_name: str
    semester: int
    exam_type: ExamType
    hours: int
    created_at: datetime
