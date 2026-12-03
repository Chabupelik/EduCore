from __future__ import annotations

import enum


class StudentStatus(enum.StrEnum):
    active = "active"
    academic_leave = "academic_leave"
    expelled = "expelled"
    graduated = "graduated"


class ExamType(enum.StrEnum):
    exam = "exam"
    credit = "credit"
    diff_credit = "diff_credit"


class GradeValue(enum.StrEnum):
    five = "5"
    four = "4"
    three = "3"
    two = "2"
    passed = "passed"
    failed = "failed"
    absent = "absent"


class UserRole(enum.StrEnum):
    admin = "admin"
    staff = "staff"
    viewer = "viewer"
