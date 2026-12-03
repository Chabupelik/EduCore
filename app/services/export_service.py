from __future__ import annotations

from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from app.schemas.report import (
    DebtsReportResponse,
    DepartmentsSummaryReportResponse,
    ExamSheetReportResponse,
    GroupSummaryReportResponse,
    StudentGradebookReportResponse,
)

_HEADER_FILL = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
_TITLE_FONT = Font(name="Calibri", size=14, bold=True, color="0F172A")
_SUBTITLE_FONT = Font(name="Calibri", size=10, color="475569")
_CELL_FONT = Font(name="Calibri", size=10, color="0F172A")
_BORDER_SIDE = Side(border_style="thin", color="CBD5E1")
_CELL_BORDER = Border(
    left=_BORDER_SIDE,
    right=_BORDER_SIDE,
    top=_BORDER_SIDE,
    bottom=_BORDER_SIDE,
)


def build_styled_workbook(
    *,
    sheet_name: str,
    title: str,
    subtitle_lines: list[str],
    headers: list[str],
    rows: list[list[Any]],
) -> bytes:
    """Генерация форматированного Excel-документа (.xlsx)."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = sheet_name[:31]

    row_idx = 1
    ws.cell(row=row_idx, column=1, value=title).font = _TITLE_FONT
    row_idx += 1

    for line in subtitle_lines:
        ws.cell(row=row_idx, column=1, value=line).font = _SUBTITLE_FONT
        row_idx += 1

    row_idx += 1
    header_row = row_idx
    for col_idx, header in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True
        )
        cell.border = _CELL_BORDER
    ws.row_dimensions[header_row].height = 24

    for data_row in rows:
        row_idx += 1
        for col_idx, value in enumerate(data_row, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=value)
            cell.font = _CELL_FONT
            cell.border = _CELL_BORDER
            cell.alignment = Alignment(vertical="center", wrap_text=True)

    for col_idx, header in enumerate(headers, start=1):
        max_len = len(str(header))
        for r in range(header_row + 1, row_idx + 1):
            val = ws.cell(row=r, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(
            max(max_len + 4, 12), 46
        )

    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_student_gradebook_xlsx(report: StudentGradebookReportResponse) -> bytes:
    rows: list[list[Any]] = []
    for sem in report.semesters:
        for item in sem.items:
            rows.append(
                [
                    sem.semester,
                    item.discipline_code or "—",
                    item.discipline_name,
                    item.exam_type_label,
                    item.hours,
                    item.effective_grade_label or "Не выставлена",
                    item.effective_exam_date.isoformat()
                    if item.effective_exam_date
                    else "—",
                    item.effective_teacher_name or "—",
                    item.effective_attempt or "—",
                ]
            )

    gpa_str = f"{report.average_gpa:.2f}" if report.average_gpa is not None else "—"
    return build_styled_workbook(
        sheet_name="Зачетная книжка",
        title=f"Зачётная книжка № {report.record_book_number} — {report.full_name}",
        subtitle_lines=[
            (
                f"Отделение: {report.department_name} | "
                f"Специальность: {report.specialty_code} {report.specialty_name}"
            ),
            (
                f"Группа: {report.group_name} | Статус: {report.status_label} | "
                f"Средний балл: {gpa_str} | Задолженностей: {report.debts_count}"
            ),
        ],
        headers=[
            "Семестр",
            "Код",
            "Дисциплина",
            "Контроль",
            "Часы",
            "Итоговая оценка",
            "Дата сдачи",
            "Преподаватель",
            "Попытка",
        ],
        rows=rows,
    )


def export_exam_sheet_xlsx(report: ExamSheetReportResponse) -> bytes:
    rows: list[list[Any]] = [
        [
            idx,
            row.record_book_number,
            row.full_name,
            row.grade_label,
            row.exam_date.isoformat() if row.exam_date else "—",
            row.teacher_full_name or "—",
            row.attempt or "—",
        ]
        for idx, row in enumerate(report.rows, start=1)
    ]
    gpa_str = f"{report.average_gpa:.2f}" if report.average_gpa is not None else "—"
    return build_styled_workbook(
        sheet_name="Ведомость",
        title=f"Ведомость группы {report.group_name} — {report.discipline_name}",
        subtitle_lines=[
            (
                f"Отделение: {report.department_name} | "
                f"Специальность: {report.specialty_code} {report.specialty_name}"
            ),
            (
                f"Семестр: {report.semester} | Тип контроля: {report.exam_type_label} | "
                f"Часы: {report.hours} | Средний балл: {gpa_str}"
            ),
        ],
        headers=[
            "№",
            "№ зачётки",
            "ФИО студента",
            "Оценка",
            "Дата сдачи",
            "Преподаватель",
            "Попытка",
        ],
        rows=rows,
    )


def export_group_summary_xlsx(report: GroupSummaryReportResponse) -> bytes:
    headers = ["№", "№ зачётки", "ФИО студента"]
    headers.extend(
        f"{col.discipline_name} ({col.semester} сем.)" for col in report.columns
    )
    headers.extend(["Средний балл", "Задолженностей"])

    rows: list[list[Any]] = []
    for idx, row in enumerate(report.rows, start=1):
        line: list[Any] = [idx, row.record_book_number, row.full_name]
        for col in report.columns:
            line.append(row.grade_labels.get(col.curriculum_item_id, "—"))
        line.append(row.average_gpa if row.average_gpa is not None else "—")
        line.append(row.debts_count)
        rows.append(line)

    sem_text = f"{report.semester} семестр" if report.semester else "Все семестры"
    gpa_str = f"{report.average_gpa:.2f}" if report.average_gpa is not None else "—"
    return build_styled_workbook(
        sheet_name="Сводная ведомость",
        title=f"Сводная ведомость успеваемости группы {report.group_name} ({sem_text})",
        subtitle_lines=[
            (
                f"Отделение: {report.department_name} | "
                f"Специальность: {report.specialty_code} {report.specialty_name} | "
                f"Средний балл: {gpa_str}"
            ),
        ],
        headers=headers,
        rows=rows,
    )


def export_debts_xlsx(report: DebtsReportResponse) -> bytes:
    rows: list[list[Any]] = [
        [
            idx,
            item.department_name,
            item.group_name,
            item.record_book_number,
            item.student_full_name,
            item.semester,
            item.discipline_name,
            item.exam_type_label,
            item.last_grade_label,
            item.reason,
            item.last_exam_date.isoformat() if item.last_exam_date else "—",
        ]
        for idx, item in enumerate(report.items, start=1)
    ]
    return build_styled_workbook(
        sheet_name="Задолженности",
        title="Отчёт по академическим задолженностям",
        subtitle_lines=[
            (
                f"Всего задолженностей: {report.total_debts} | "
                f"Студентов с задолженностями: {report.affected_students_count}"
            ),
        ],
        headers=[
            "№",
            "Отделение",
            "Группа",
            "№ зачётки",
            "ФИО студента",
            "Семестр",
            "Дисциплина",
            "Контроль",
            "Последняя отметка",
            "Причина",
            "Дата последней попытки",
        ],
        rows=rows,
    )


def export_departments_summary_xlsx(
    report: DepartmentsSummaryReportResponse,
) -> bytes:
    rows: list[list[Any]] = [
        [
            item.department_name,
            item.specialty_code,
            item.specialty_name,
            item.groups_count,
            item.active_students_count,
            item.total_grade_records,
            item.average_gpa if item.average_gpa is not None else "—",
            f"{item.pass_rate_percent:.1f}%"
            if item.pass_rate_percent is not None
            else "—",
            f"{item.quality_rate_percent:.1f}%"
            if item.quality_rate_percent is not None
            else "—",
            item.debts_count,
        ]
        for item in report.items
    ]
    sem_text = (
        f"Семестр: {report.semester}" if report.semester else "Весь период обучения"
    )
    return build_styled_workbook(
        sheet_name="Сводка по отделениям",
        title="Сводный отчёт по отделениям и специальностям",
        subtitle_lines=[sem_text],
        headers=[
            "Отделение",
            "Код специальности",
            "Специальность",
            "Групп",
            "Активных студентов",
            "Итоговых оценок",
            "Средний балл",
            "Успеваемость",
            "Качество знаний (4 и 5)",
            "Задолженностей",
        ],
        rows=rows,
    )
