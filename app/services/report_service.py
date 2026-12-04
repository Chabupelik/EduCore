from __future__ import annotations

from collections import defaultdict
from typing import Annotated

import redis.asyncio as redis
from fastapi import Depends, HTTPException, status
from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import REPORTS_NS, VersionedCache
from app.db.database import DbSession
from app.db.redis_client import RedisClient
from app.models.curriculum import CurriculumItem
from app.models.department import Department
from app.models.discipline import Discipline
from app.models.enums import ExamType, GradeValue, StudentStatus
from app.models.grade_record import GradeRecord
from app.models.group import Group
from app.models.specialty import Specialty
from app.models.student import Student
from app.models.teacher import Teacher
from app.repositories.curriculum_repo import CurriculumRepository
from app.repositories.department_repo import DepartmentRepository
from app.repositories.discipline_repo import DisciplineRepository
from app.repositories.grade_repo import GradeRecordRepository
from app.repositories.group_repo import GroupRepository
from app.repositories.specialty_repo import SpecialtyRepository
from app.repositories.student_repo import StudentRepository
from app.repositories.teacher_repo import TeacherRepository
from app.schemas.report import (
    DashboardSummaryResponse,
    DebtRecordResponse,
    DebtsReportResponse,
    DepartmentsSummaryReportResponse,
    ExamSheetReportResponse,
    ExamSheetRowResponse,
    GradeAttemptInfo,
    GradebookEntryResponse,
    GradebookSemesterResponse,
    GroupSummaryColumn,
    GroupSummaryReportResponse,
    GroupSummaryRow,
    SpecialtySummaryRow,
    StudentGradebookReportResponse,
)
from app.services.auth_service import format_full_name
from app.services.common import require_found
from app.services.grade_rules import (
    DEBT_GRADES,
    EXAM_TYPE_LABELS,
    GRADE_LABELS,
    NUMERIC_GRADE_MAP,
    PASSING_GRADES,
    STUDENT_STATUS_LABELS,
    select_effective_record,
)


def _calc_gpa(grades: list[str]) -> float | None:
    nums = [NUMERIC_GRADE_MAP[g] for g in grades if g in NUMERIC_GRADE_MAP]
    if not nums:
        return None
    return round(sum(nums) / len(nums), 2)


def _calc_rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round((numerator / denominator) * 100, 1)


_DASH_ADAPTER = TypeAdapter(DashboardSummaryResponse)
_GRADEBOOK_ADAPTER = TypeAdapter(StudentGradebookReportResponse)
_GROUP_SUMMARY_ADAPTER = TypeAdapter(GroupSummaryReportResponse)
_DEBTS_ADAPTER = TypeAdapter(DebtsReportResponse)
_DEPS_SUMMARY_ADAPTER = TypeAdapter(DepartmentsSummaryReportResponse)


class ReportService:
    """Аналитика и формирование выходных отчётов учебной части."""

    def __init__(
        self,
        session: AsyncSession,
        redis_client: redis.Redis | None = None,
    ) -> None:
        self.session = session
        self.cache = VersionedCache(redis_client)
        self.department_repo = DepartmentRepository(session)
        self.specialty_repo = SpecialtyRepository(session)
        self.group_repo = GroupRepository(session)
        self.student_repo = StudentRepository(session)
        self.teacher_repo = TeacherRepository(session)
        self.discipline_repo = DisciplineRepository(session)
        self.curriculum_repo = CurriculumRepository(session)
        self.grade_repo = GradeRecordRepository(session)

    async def get_dashboard_summary(self) -> DashboardSummaryResponse:
        async def _compute() -> DashboardSummaryResponse:
            deps = int(
                (
                    await self.session.execute(
                        select(func.count()).select_from(Department)
                    )
                ).scalar_one()
            )
            specs = int(
                (
                    await self.session.execute(
                        select(func.count()).select_from(Specialty)
                    )
                ).scalar_one()
            )
            groups = int(
                (
                    await self.session.execute(select(func.count()).select_from(Group))
                ).scalar_one()
            )
            active_students = int(
                (
                    await self.session.execute(
                        select(func.count())
                        .select_from(Student)
                        .where(Student.status == StudentStatus.active.value)
                    )
                ).scalar_one()
            )
            teachers = int(
                (
                    await self.session.execute(
                        select(func.count()).select_from(Teacher)
                    )
                ).scalar_one()
            )
            disciplines = int(
                (
                    await self.session.execute(
                        select(func.count()).select_from(Discipline)
                    )
                ).scalar_one()
            )

            debts_report = await self.get_debts_report()
            all_grades = await self.grade_repo.list_all_for_reports()
            latest_by_pair: dict[tuple[int, int], list[GradeRecord]] = defaultdict(list)
            for rec, *_ in all_grades:
                latest_by_pair[(rec.student_id, rec.curriculum_item_id)].append(rec)
            effective_grades = [
                eff.grade
                for recs in latest_by_pair.values()
                if (eff := select_effective_record(recs)) is not None
            ]

            return DashboardSummaryResponse(
                departments_count=deps,
                specialties_count=specs,
                groups_count=groups,
                active_students_count=active_students,
                teachers_count=teachers,
                disciplines_count=disciplines,
                debts_count=debts_report.total_debts,
                average_gpa=_calc_gpa(effective_grades),
            )

        return await self.cache.get_or_compute(
            namespace=REPORTS_NS,
            subkey="dashboard",
            ttl_seconds=120,
            adapter=_DASH_ADAPTER,
            compute=_compute,
        )

    async def get_student_gradebook(
        self, student_id: int, semester: int | None = None
    ) -> StudentGradebookReportResponse:
        async def _compute() -> StudentGradebookReportResponse:
            return await self._build_student_gradebook(student_id, semester)

        return await self.cache.get_or_compute(
            namespace=REPORTS_NS,
            subkey=f"gradebook:{student_id}:sem={semester}",
            ttl_seconds=120,
            adapter=_GRADEBOOK_ADAPTER,
            compute=_compute,
        )

    async def _build_student_gradebook(
        self, student_id: int, semester: int | None = None
    ) -> StudentGradebookReportResponse:
        student, group, spec, dep = require_found(
            await self.student_repo.get_enriched(student_id),
            "Студент не найден",
        )
        curriculum_rows = await self.curriculum_repo.list_enriched(
            specialty_id=spec.id, semester=semester
        )
        grade_rows = await self.grade_repo.list_enriched(
            student_id=student.id, semester=semester
        )

        attempts_by_item: dict[int, list[tuple[GradeRecord, Teacher]]] = defaultdict(
            list
        )
        for rec, _, _, item, _, teacher in grade_rows:
            attempts_by_item[item.id].append((rec, teacher))

        semesters_map: dict[int, list[GradebookEntryResponse]] = defaultdict(list)
        effective_grade_values: list[str] = []
        passed_count = 0
        debts_count = 0

        for item, _, disc in curriculum_rows:
            raw_attempts = sorted(
                attempts_by_item.get(item.id, []),
                key=lambda pair: (pair[0].attempt, pair[0].exam_date, pair[0].id),
            )
            effective_rec = select_effective_record([r for r, _ in raw_attempts])
            effective_teacher_name: str | None = None
            if effective_rec is not None:
                for rec, teacher in raw_attempts:
                    if rec.id == effective_rec.id:
                        effective_teacher_name = format_full_name(
                            teacher.last_name, teacher.first_name, teacher.middle_name
                        )
                        break

            is_debt = effective_rec is not None and effective_rec.grade in DEBT_GRADES
            if effective_rec is not None:
                effective_grade_values.append(effective_rec.grade)
                if effective_rec.grade in PASSING_GRADES:
                    passed_count += 1
                if is_debt:
                    debts_count += 1

            semesters_map[item.semester].append(
                GradebookEntryResponse(
                    curriculum_item_id=item.id,
                    discipline_id=disc.id,
                    discipline_code=disc.code,
                    discipline_name=disc.name,
                    semester=item.semester,
                    exam_type=ExamType(item.exam_type),
                    exam_type_label=EXAM_TYPE_LABELS[item.exam_type],
                    hours=item.hours,
                    effective_grade=(
                        GradeValue(effective_rec.grade) if effective_rec else None
                    ),
                    effective_grade_label=(
                        GRADE_LABELS[effective_rec.grade] if effective_rec else None
                    ),
                    effective_exam_date=(
                        effective_rec.exam_date if effective_rec else None
                    ),
                    effective_teacher_name=effective_teacher_name,
                    effective_attempt=(
                        effective_rec.attempt if effective_rec else None
                    ),
                    is_debt=is_debt,
                    attempts=[
                        GradeAttemptInfo(
                            id=rec.id,
                            attempt=rec.attempt,
                            grade=GradeValue(rec.grade),
                            grade_label=GRADE_LABELS[rec.grade],
                            exam_date=rec.exam_date,
                            teacher_id=teacher.id,
                            teacher_full_name=format_full_name(
                                teacher.last_name,
                                teacher.first_name,
                                teacher.middle_name,
                            ),
                        )
                        for rec, teacher in raw_attempts
                    ],
                )
            )

        semesters = [
            GradebookSemesterResponse(semester=sem, items=semesters_map[sem])
            for sem in sorted(semesters_map.keys())
        ]

        return StudentGradebookReportResponse(
            student_id=student.id,
            record_book_number=student.record_book_number,
            full_name=format_full_name(
                student.last_name, student.first_name, student.middle_name
            ),
            status=StudentStatus(student.status),
            status_label=STUDENT_STATUS_LABELS[student.status],
            group_id=group.id,
            group_name=group.name,
            admission_year=group.admission_year,
            specialty_code=spec.code,
            specialty_name=spec.name,
            department_name=dep.name,
            average_gpa=_calc_gpa(effective_grade_values),
            passed_count=passed_count,
            total_curriculum_count=len(curriculum_rows),
            debts_count=debts_count,
            semesters=semesters,
        )

    async def get_exam_sheet(
        self, group_id: int, curriculum_item_id: int
    ) -> ExamSheetReportResponse:
        group, spec, dep, _ = require_found(
            await self.group_repo.get_enriched(group_id),
            "Группа не найдена",
        )
        item, _, disc = require_found(
            await self.curriculum_repo.get_enriched(curriculum_item_id),
            "Пункт учебного плана не найден",
        )
        if item.specialty_id != spec.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Выбранная дисциплина не относится к специальности этой группы",
            )

        students = await self.student_repo.list_enriched(group_id=group.id)
        raw_grades = await self.grade_repo.list_for_group_and_item(group.id, item.id)
        by_student: dict[int, list[tuple[GradeRecord, Teacher]]] = defaultdict(list)
        for rec, teacher in raw_grades:
            by_student[rec.student_id].append((rec, teacher))

        stats: dict[str, int] = {
            "5": 0,
            "4": 0,
            "3": 0,
            "2": 0,
            "passed": 0,
            "failed": 0,
            "absent": 0,
            "missing": 0,
        }
        rows: list[ExamSheetRowResponse] = []
        effective_grades: list[str] = []

        for student, _, _, _ in students:
            recs_pairs = by_student.get(student.id, [])
            eff = select_effective_record([r for r, _ in recs_pairs])
            teacher_name: str | None = None
            if eff is not None:
                for rec, teacher in recs_pairs:
                    if rec.id == eff.id:
                        teacher_name = format_full_name(
                            teacher.last_name, teacher.first_name, teacher.middle_name
                        )
                        break
                stats[eff.grade] = stats.get(eff.grade, 0) + 1
                effective_grades.append(eff.grade)
            else:
                stats["missing"] += 1

            rows.append(
                ExamSheetRowResponse(
                    student_id=student.id,
                    record_book_number=student.record_book_number,
                    full_name=format_full_name(
                        student.last_name, student.first_name, student.middle_name
                    ),
                    grade=GradeValue(eff.grade) if eff else None,
                    grade_label=GRADE_LABELS[eff.grade] if eff else "Не выставлена",
                    exam_date=eff.exam_date if eff else None,
                    teacher_full_name=teacher_name,
                    attempt=eff.attempt if eff else None,
                )
            )

        return ExamSheetReportResponse(
            group_id=group.id,
            group_name=group.name,
            specialty_code=spec.code,
            specialty_name=spec.name,
            department_name=dep.name,
            curriculum_item_id=item.id,
            discipline_name=disc.name,
            semester=item.semester,
            exam_type=ExamType(item.exam_type),
            exam_type_label=EXAM_TYPE_LABELS[item.exam_type],
            hours=item.hours,
            rows=rows,
            average_gpa=_calc_gpa(effective_grades),
            stats=stats,
        )

    async def get_group_summary(
        self, group_id: int, semester: int | None = None
    ) -> GroupSummaryReportResponse:
        async def _compute() -> GroupSummaryReportResponse:
            return await self._build_group_summary(group_id, semester)

        return await self.cache.get_or_compute(
            namespace=REPORTS_NS,
            subkey=f"group_summary:{group_id}:sem={semester}",
            ttl_seconds=120,
            adapter=_GROUP_SUMMARY_ADAPTER,
            compute=_compute,
        )

    async def _build_group_summary(
        self, group_id: int, semester: int | None = None
    ) -> GroupSummaryReportResponse:
        group, spec, dep, _ = require_found(
            await self.group_repo.get_enriched(group_id),
            "Группа не найдена",
        )
        curriculum_rows = await self.curriculum_repo.list_enriched(
            specialty_id=spec.id, semester=semester
        )
        students = await self.student_repo.list_enriched(group_id=group.id)
        grade_rows = await self.grade_repo.list_enriched(
            group_id=group.id, semester=semester
        )

        records_map: dict[tuple[int, int], list[GradeRecord]] = defaultdict(list)
        for rec, st, _, item, _, _ in grade_rows:
            records_map[(st.id, item.id)].append(rec)

        columns = [
            GroupSummaryColumn(
                curriculum_item_id=item.id,
                discipline_name=disc.name,
                semester=item.semester,
                exam_type=ExamType(item.exam_type),
                exam_type_label=EXAM_TYPE_LABELS[item.exam_type],
            )
            for item, _, disc in curriculum_rows
        ]

        rows: list[GroupSummaryRow] = []
        all_effective: list[str] = []

        for student, _, _, _ in students:
            grades_dict: dict[int, GradeValue | None] = {}
            labels_dict: dict[int, str] = {}
            student_effective: list[str] = []
            debts = 0

            for col in columns:
                eff = select_effective_record(
                    records_map.get((student.id, col.curriculum_item_id), [])
                )
                if eff is not None:
                    grades_dict[col.curriculum_item_id] = GradeValue(eff.grade)
                    labels_dict[col.curriculum_item_id] = GRADE_LABELS[eff.grade]
                    student_effective.append(eff.grade)
                    all_effective.append(eff.grade)
                    if eff.grade in DEBT_GRADES:
                        debts += 1
                else:
                    grades_dict[col.curriculum_item_id] = None
                    labels_dict[col.curriculum_item_id] = "—"

            rows.append(
                GroupSummaryRow(
                    student_id=student.id,
                    record_book_number=student.record_book_number,
                    full_name=format_full_name(
                        student.last_name, student.first_name, student.middle_name
                    ),
                    grades=grades_dict,
                    grade_labels=labels_dict,
                    average_gpa=_calc_gpa(student_effective),
                    debts_count=debts,
                )
            )

        passed_total = sum(1 for g in all_effective if g in PASSING_GRADES)
        numeric_grades = [g for g in all_effective if g in NUMERIC_GRADE_MAP]
        quality_total = sum(1 for g in numeric_grades if g in ("4", "5"))

        return GroupSummaryReportResponse(
            group_id=group.id,
            group_name=group.name,
            specialty_code=spec.code,
            specialty_name=spec.name,
            department_name=dep.name,
            semester=semester,
            columns=columns,
            rows=rows,
            average_gpa=_calc_gpa(all_effective),
            pass_rate_percent=_calc_rate(passed_total, len(all_effective)),
            quality_rate_percent=_calc_rate(quality_total, len(numeric_grades)),
        )

    async def get_debts_report(
        self,
        *,
        department_id: int | None = None,
        specialty_id: int | None = None,
        group_id: int | None = None,
        semester: int | None = None,
    ) -> DebtsReportResponse:
        async def _compute() -> DebtsReportResponse:
            return await self._build_debts_report(
                department_id=department_id,
                specialty_id=specialty_id,
                group_id=group_id,
                semester=semester,
            )

        return await self.cache.get_or_compute(
            namespace=REPORTS_NS,
            subkey=f"debts:dep={department_id}:sp={specialty_id}:grp={group_id}:sem={semester}",
            ttl_seconds=120,
            adapter=_DEBTS_ADAPTER,
            compute=_compute,
        )

    async def _build_debts_report(
        self,
        *,
        department_id: int | None = None,
        specialty_id: int | None = None,
        group_id: int | None = None,
        semester: int | None = None,
    ) -> DebtsReportResponse:
        students = await self.student_repo.list_enriched(
            group_id=group_id,
            specialty_id=specialty_id,
            department_id=department_id,
            status=StudentStatus.active.value,
        )
        curriculum_rows = await self.curriculum_repo.list_enriched(
            specialty_id=specialty_id,
            semester=semester,
        )
        curriculum_by_spec: dict[int, list[tuple[CurriculumItem, Discipline]]] = (
            defaultdict(list)
        )
        for item, spec, disc in curriculum_rows:
            curriculum_by_spec[spec.id].append((item, disc))

        all_grades = await self.grade_repo.list_all_for_reports(
            department_id=department_id,
            specialty_id=specialty_id,
            group_id=group_id,
        )
        records_by_student_item: dict[tuple[int, int], list[GradeRecord]] = defaultdict(
            list
        )
        started_items_by_group: dict[int, set[int]] = defaultdict(set)

        for rec, st, grp, _, _ in all_grades:
            records_by_student_item[(st.id, rec.curriculum_item_id)].append(rec)
            started_items_by_group[grp.id].add(rec.curriculum_item_id)

        debts: list[DebtRecordResponse] = []
        affected_students: set[int] = set()

        for student, group, spec, dep in students:
            spec_items = curriculum_by_spec.get(spec.id, [])
            group_started = started_items_by_group.get(group.id, set())

            for item, disc in spec_items:
                recs = records_by_student_item.get((student.id, item.id), [])
                eff = select_effective_record(recs)

                if eff is not None and eff.grade in DEBT_GRADES:
                    affected_students.add(student.id)
                    debts.append(
                        DebtRecordResponse(
                            student_id=student.id,
                            record_book_number=student.record_book_number,
                            student_full_name=format_full_name(
                                student.last_name,
                                student.first_name,
                                student.middle_name,
                            ),
                            group_id=group.id,
                            group_name=group.name,
                            specialty_code=spec.code,
                            department_name=dep.name,
                            curriculum_item_id=item.id,
                            semester=item.semester,
                            discipline_name=disc.name,
                            exam_type=ExamType(item.exam_type),
                            exam_type_label=EXAM_TYPE_LABELS[item.exam_type],
                            reason="Неудовлетворительная оценка / неявка",
                            last_grade=GradeValue(eff.grade),
                            last_grade_label=GRADE_LABELS[eff.grade],
                            last_exam_date=eff.exam_date,
                            attempts_count=len(recs),
                        )
                    )
                elif eff is None and (semester is not None or item.id in group_started):
                    affected_students.add(student.id)
                    debts.append(
                        DebtRecordResponse(
                            student_id=student.id,
                            record_book_number=student.record_book_number,
                            student_full_name=format_full_name(
                                student.last_name,
                                student.first_name,
                                student.middle_name,
                            ),
                            group_id=group.id,
                            group_name=group.name,
                            specialty_code=spec.code,
                            department_name=dep.name,
                            curriculum_item_id=item.id,
                            semester=item.semester,
                            discipline_name=disc.name,
                            exam_type=ExamType(item.exam_type),
                            exam_type_label=EXAM_TYPE_LABELS[item.exam_type],
                            reason="Нет отметки о сдаче",
                            last_grade=None,
                            last_grade_label="Не сдано",
                            last_exam_date=None,
                            attempts_count=0,
                        )
                    )

        return DebtsReportResponse(
            total_debts=len(debts),
            affected_students_count=len(affected_students),
            items=debts,
        )

    async def get_departments_summary(
        self, semester: int | None = None
    ) -> DepartmentsSummaryReportResponse:
        async def _compute() -> DepartmentsSummaryReportResponse:
            return await self._build_departments_summary(semester)

        return await self.cache.get_or_compute(
            namespace=REPORTS_NS,
            subkey=f"deps_summary:sem={semester}",
            ttl_seconds=120,
            adapter=_DEPS_SUMMARY_ADAPTER,
            compute=_compute,
        )

    async def _build_departments_summary(
        self, semester: int | None = None
    ) -> DepartmentsSummaryReportResponse:
        specs = await self.specialty_repo.list_with_departments()
        groups = await self.group_repo.list_enriched()
        students = await self.student_repo.list_enriched(
            status=StudentStatus.active.value
        )
        curriculum_rows = await self.curriculum_repo.list_enriched(semester=semester)
        grade_rows = await self.grade_repo.list_all_for_reports()

        allowed_item_ids = {item.id for item, _, _ in curriculum_rows}

        groups_count_by_spec: dict[int, int] = defaultdict(int)
        for grp, spec, _, _ in groups:
            groups_count_by_spec[spec.id] += 1

        students_count_by_spec: dict[int, int] = defaultdict(int)
        for _, _, spec, _ in students:
            students_count_by_spec[spec.id] += 1

        grades_by_spec_pair: dict[int, dict[tuple[int, int], list[GradeRecord]]] = (
            defaultdict(lambda: defaultdict(list))
        )
        for rec, st, _, spec, _ in grade_rows:
            if semester is not None and rec.curriculum_item_id not in allowed_item_ids:
                continue
            grades_by_spec_pair[spec.id][(st.id, rec.curriculum_item_id)].append(rec)

        debts_report = await self.get_debts_report(semester=semester)
        debts_by_spec_code: dict[str, int] = defaultdict(int)
        for d in debts_report.items:
            debts_by_spec_code[d.specialty_code] += 1

        items: list[SpecialtySummaryRow] = []
        for spec, dep_name in specs:
            eff_grades: list[str] = []
            for recs in grades_by_spec_pair[spec.id].values():
                eff = select_effective_record(recs)
                if eff is not None:
                    eff_grades.append(eff.grade)

            passed = sum(1 for g in eff_grades if g in PASSING_GRADES)
            numeric = [g for g in eff_grades if g in NUMERIC_GRADE_MAP]
            quality = sum(1 for g in numeric if g in ("4", "5"))

            items.append(
                SpecialtySummaryRow(
                    specialty_id=spec.id,
                    specialty_code=spec.code,
                    specialty_name=spec.name,
                    department_id=spec.department_id,
                    department_name=dep_name,
                    groups_count=groups_count_by_spec.get(spec.id, 0),
                    active_students_count=students_count_by_spec.get(spec.id, 0),
                    total_grade_records=len(eff_grades),
                    average_gpa=_calc_gpa(eff_grades),
                    pass_rate_percent=_calc_rate(passed, len(eff_grades)),
                    quality_rate_percent=_calc_rate(quality, len(numeric)),
                    debts_count=debts_by_spec_code.get(spec.code, 0),
                )
            )

        return DepartmentsSummaryReportResponse(semester=semester, items=items)


def get_report_service(session: DbSession, redis: RedisClient) -> ReportService:
    return ReportService(session, redis_client=redis)


ReportSrv = Annotated[ReportService, Depends(get_report_service)]
