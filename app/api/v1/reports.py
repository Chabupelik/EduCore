from __future__ import annotations

from io import BytesIO
from urllib.parse import quote

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import CurrentUser
from app.schemas.report import (
    DashboardSummaryResponse,
    DebtsReportResponse,
    DepartmentsSummaryReportResponse,
    ExamSheetReportResponse,
    GroupSummaryReportResponse,
    StudentGradebookReportResponse,
)
from app.services.export_service import (
    export_debts_xlsx,
    export_departments_summary_xlsx,
    export_exam_sheet_xlsx,
    export_group_summary_xlsx,
    export_student_gradebook_xlsx,
)
from app.services.report_service import ReportSrv

router = APIRouter(prefix="/reports", tags=["reports"])

_XLSX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _xlsx_response(
    content: bytes, ascii_name: str, utf8_name: str
) -> StreamingResponse:
    encoded = quote(utf8_name)
    return StreamingResponse(
        BytesIO(content),
        media_type=_XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": (
                f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded}"
            )
        },
    )


@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def get_dashboard(
    _user: CurrentUser,
    service: ReportSrv,
) -> DashboardSummaryResponse:
    return await service.get_dashboard_summary()


@router.get("/gradebook/{student_id}", response_model=StudentGradebookReportResponse)
async def get_student_gradebook(
    student_id: int,
    _user: CurrentUser,
    service: ReportSrv,
    semester: int | None = Query(default=None, ge=1, le=12),
) -> StudentGradebookReportResponse:
    return await service.get_student_gradebook(student_id, semester=semester)


@router.get("/gradebook/{student_id}/export")
async def export_student_gradebook(
    student_id: int,
    _user: CurrentUser,
    service: ReportSrv,
    semester: int | None = Query(default=None, ge=1, le=12),
) -> StreamingResponse:
    report = await service.get_student_gradebook(student_id, semester=semester)
    xlsx = await run_in_threadpool(export_student_gradebook_xlsx, report)
    return _xlsx_response(
        xlsx,
        f"gradebook_{student_id}.xlsx",
        f"Зачетка_{report.record_book_number}.xlsx",
    )


@router.get("/exam-sheet", response_model=ExamSheetReportResponse)
async def get_exam_sheet(
    _user: CurrentUser,
    service: ReportSrv,
    group_id: int = Query(..., ge=1),
    curriculum_item_id: int = Query(..., ge=1),
) -> ExamSheetReportResponse:
    return await service.get_exam_sheet(group_id, curriculum_item_id)


@router.get("/exam-sheet/export")
async def export_exam_sheet(
    _user: CurrentUser,
    service: ReportSrv,
    group_id: int = Query(..., ge=1),
    curriculum_item_id: int = Query(..., ge=1),
) -> StreamingResponse:
    report = await service.get_exam_sheet(group_id, curriculum_item_id)
    xlsx = await run_in_threadpool(export_exam_sheet_xlsx, report)
    return _xlsx_response(
        xlsx,
        f"exam_sheet_{group_id}_{curriculum_item_id}.xlsx",
        f"Ведомость_{report.group_name}_{report.discipline_name}.xlsx",
    )


@router.get("/group-summary", response_model=GroupSummaryReportResponse)
async def get_group_summary(
    _user: CurrentUser,
    service: ReportSrv,
    group_id: int = Query(..., ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
) -> GroupSummaryReportResponse:
    return await service.get_group_summary(group_id, semester=semester)


@router.get("/group-summary/export")
async def export_group_summary(
    _user: CurrentUser,
    service: ReportSrv,
    group_id: int = Query(..., ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
) -> StreamingResponse:
    report = await service.get_group_summary(group_id, semester=semester)
    xlsx = await run_in_threadpool(export_group_summary_xlsx, report)
    return _xlsx_response(
        xlsx,
        f"group_summary_{group_id}.xlsx",
        f"Сводная_ведомость_{report.group_name}.xlsx",
    )


@router.get("/debts", response_model=DebtsReportResponse)
async def get_debts(
    _user: CurrentUser,
    service: ReportSrv,
    department_id: int | None = Query(default=None, ge=1),
    specialty_id: int | None = Query(default=None, ge=1),
    group_id: int | None = Query(default=None, ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
) -> DebtsReportResponse:
    return await service.get_debts_report(
        department_id=department_id,
        specialty_id=specialty_id,
        group_id=group_id,
        semester=semester,
    )


@router.get("/debts/export")
async def export_debts(
    _user: CurrentUser,
    service: ReportSrv,
    department_id: int | None = Query(default=None, ge=1),
    specialty_id: int | None = Query(default=None, ge=1),
    group_id: int | None = Query(default=None, ge=1),
    semester: int | None = Query(default=None, ge=1, le=12),
) -> StreamingResponse:
    report = await service.get_debts_report(
        department_id=department_id,
        specialty_id=specialty_id,
        group_id=group_id,
        semester=semester,
    )
    xlsx = await run_in_threadpool(export_debts_xlsx, report)
    return _xlsx_response(
        xlsx,
        "academic_debts.xlsx",
        "Задолженности_студентов.xlsx",
    )


@router.get("/departments-summary", response_model=DepartmentsSummaryReportResponse)
async def get_departments_summary(
    _user: CurrentUser,
    service: ReportSrv,
    semester: int | None = Query(default=None, ge=1, le=12),
) -> DepartmentsSummaryReportResponse:
    return await service.get_departments_summary(semester=semester)


@router.get("/departments-summary/export")
async def export_departments_summary(
    _user: CurrentUser,
    service: ReportSrv,
    semester: int | None = Query(default=None, ge=1, le=12),
) -> StreamingResponse:
    report = await service.get_departments_summary(semester=semester)
    xlsx = await run_in_threadpool(export_departments_summary_xlsx, report)
    return _xlsx_response(
        xlsx,
        "departments_summary.xlsx",
        "Сводка_по_отделениям.xlsx",
    )
