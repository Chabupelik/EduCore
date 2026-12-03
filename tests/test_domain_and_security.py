from __future__ import annotations

from datetime import UTC, date, datetime
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.api.dependencies import RateLimiter
from app.core.security import generate_session_token, hash_password, verify_password
from app.main import app
from app.models.enums import ExamType, GradeValue, StudentStatus, UserRole
from app.models.grade_record import GradeRecord
from app.schemas.auth import CurrentUserResponse
from app.schemas.report import (
    ExamSheetReportResponse,
    ExamSheetRowResponse,
    GradeAttemptInfo,
    GradebookEntryResponse,
    GradebookSemesterResponse,
    StudentGradebookReportResponse,
)
from app.services.auth_service import get_auth_service
from app.services.export_service import (
    export_exam_sheet_xlsx,
    export_student_gradebook_xlsx,
)
from app.services.grade_rules import (
    select_effective_record,
    validate_grade_for_exam_type,
)


def test_argon2_password_hashing() -> None:
    hashed = hash_password("StrongPass123!")
    assert hashed.startswith("$argon2id$")
    assert verify_password("StrongPass123!", hashed) is True
    assert verify_password("WrongPass!", hashed) is False


def test_session_token_uniqueness() -> None:
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert len(t1) >= 32
    assert t1 != t2


def test_validate_grade_for_exam_type() -> None:
    validate_grade_for_exam_type(ExamType.exam.value, GradeValue.five)
    validate_grade_for_exam_type(ExamType.diff_credit.value, GradeValue.four)
    validate_grade_for_exam_type(ExamType.credit.value, GradeValue.passed)
    validate_grade_for_exam_type(ExamType.credit.value, GradeValue.absent)

    with pytest.raises(HTTPException) as exc_exam:
        validate_grade_for_exam_type(ExamType.exam.value, GradeValue.passed)
    assert exc_exam.value.status_code == 422

    with pytest.raises(HTTPException) as exc_credit:
        validate_grade_for_exam_type(ExamType.credit.value, GradeValue.five)
    assert exc_credit.value.status_code == 422


def test_select_effective_record_picks_latest_attempt() -> None:
    r1 = GradeRecord(
        id=1,
        student_id=10,
        curriculum_item_id=20,
        teacher_id=3,
        grade=GradeValue.two.value,
        exam_date=date(2026, 1, 15),
        attempt=1,
        created_at=datetime.now(UTC),
    )
    r2 = GradeRecord(
        id=2,
        student_id=10,
        curriculum_item_id=20,
        teacher_id=3,
        grade=GradeValue.four.value,
        exam_date=date(2026, 2, 1),
        attempt=2,
        created_at=datetime.now(UTC),
    )
    assert select_effective_record([]) is None
    effective = select_effective_record([r1, r2])
    assert effective is not None
    assert effective.id == 2
    assert effective.grade == GradeValue.four.value


def test_excel_exports_produce_valid_workbooks() -> None:
    gradebook = StudentGradebookReportResponse(
        student_id=1,
        record_book_number="24-001",
        full_name="Иванов Иван Иванович",
        status=StudentStatus.active,
        status_label="Обучается",
        group_id=1,
        group_name="ИС-21",
        admission_year=2024,
        specialty_code="09.02.07",
        specialty_name="Информационные системы и программирование",
        department_name="Информационные технологии",
        average_gpa=4.5,
        passed_count=1,
        total_curriculum_count=1,
        debts_count=0,
        semesters=[
            GradebookSemesterResponse(
                semester=1,
                items=[
                    GradebookEntryResponse(
                        curriculum_item_id=1,
                        discipline_id=1,
                        discipline_code="ОП.01",
                        discipline_name="Базы данных",
                        semester=1,
                        exam_type=ExamType.exam,
                        exam_type_label="Экзамен",
                        hours=72,
                        effective_grade=GradeValue.five,
                        effective_grade_label="5 (отлично)",
                        effective_exam_date=date(2026, 1, 20),
                        effective_teacher_name="Петров Пётр Петрович",
                        effective_attempt=1,
                        is_debt=False,
                        attempts=[
                            GradeAttemptInfo(
                                id=1,
                                attempt=1,
                                grade=GradeValue.five,
                                grade_label="5 (отлично)",
                                exam_date=date(2026, 1, 20),
                                teacher_id=1,
                                teacher_full_name="Петров Пётр Петрович",
                            )
                        ],
                    )
                ],
            )
        ],
    )
    wb_bytes = export_student_gradebook_xlsx(gradebook)
    wb = load_workbook(BytesIO(wb_bytes))
    assert "Зачетная книжка" in wb.sheetnames
    ws = wb["Зачетная книжка"]
    assert "24-001" in str(ws["A1"].value)

    sheet = ExamSheetReportResponse(
        group_id=1,
        group_name="ИС-21",
        specialty_code="09.02.07",
        specialty_name="ИСиП",
        department_name="ИТ",
        curriculum_item_id=1,
        discipline_name="Базы данных",
        semester=1,
        exam_type=ExamType.exam,
        exam_type_label="Экзамен",
        hours=72,
        rows=[
            ExamSheetRowResponse(
                student_id=1,
                record_book_number="24-001",
                full_name="Иванов Иван Иванович",
                grade=GradeValue.five,
                grade_label="5 (отлично)",
                exam_date=date(2026, 1, 20),
                teacher_full_name="Петров Пётр Петрович",
                attempt=1,
            )
        ],
        average_gpa=5.0,
        stats={"5": 1},
    )
    sheet_bytes = export_exam_sheet_xlsx(sheet)
    wb2 = load_workbook(BytesIO(sheet_bytes))
    assert "Ведомость" in wb2.sheetnames


def test_httponly_cookie_csrf_and_security_headers() -> None:
    fake_user = CurrentUserResponse(
        id=1,
        username="admin",
        last_name="Админ",
        first_name="Тест",
        middle_name=None,
        full_name="Админ Тест",
        role=UserRole.admin,
        is_active=True,
        created_at=datetime.now(UTC),
    )

    class FakeAuthService:
        async def login(self, _body):
            return "secret-session-token-xyz", SimpleNamespace(
                expires_in_seconds=3600,
                user=fake_user,
            )

        async def authenticate(self, _token):
            return fake_user

        async def logout(self, _token, _user):
            return None

    async def noop_rate_limit() -> None:
        return None

    app.dependency_overrides[get_auth_service] = lambda: FakeAuthService()
    for route in app.routes:
        if getattr(route, "path", None) == "/api/auth/login":
            dependant = getattr(route, "dependant", None)
            if dependant is not None:
                for d in dependant.dependencies:
                    if isinstance(d.call, RateLimiter):
                        app.dependency_overrides[d.call] = noop_rate_limit

    try:
        client = TestClient(
            app, base_url="https://testserver", raise_server_exceptions=False
        )
        ping = client.get("/api/ping")
        assert ping.status_code == 200
        assert ping.headers.get("x-content-type-options") == "nosniff"
        assert ping.headers.get("x-frame-options") == "DENY"

        res = client.post(
            "/api/auth/login",
            json={"username": "admin", "password": "pw"},
        )
        assert res.status_code == 200
        body = res.json()
        assert "token" not in body
        set_cookie = res.headers.get("set-cookie", "").lower()
        assert "educore_session=secret-session-token-xyz" in set_cookie
        assert "httponly" in set_cookie
        assert "samesite=lax" in set_cookie
        assert "secure" in set_cookie

        csrf_res = client.post(
            "/api/auth/logout",
            headers={"Origin": "https://evil.example.com"},
        )
        assert csrf_res.status_code == 403

        ok_logout = client.post(
            "/api/auth/logout",
            headers={"Origin": "https://testserver"},
        )
        assert ok_logout.status_code == 204
    finally:
        app.dependency_overrides.clear()
