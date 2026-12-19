from __future__ import annotations

from io import BytesIO

import pytest
from httpx import AsyncClient
from openpyxl import load_workbook

from tests.conftest import bootstrap_admin


@pytest.mark.asyncio
async def test_gradebook_batch_sheet_retakes_and_all_reports_api(
    api_client: AsyncClient,
) -> None:
    await bootstrap_admin(api_client)

    dep_id = (
        await api_client.post(
            "/api/departments",
            json={"name": "Отделение ИТ", "short_name": "ИТ"},
        )
    ).json()["id"]

    spec_it = (
        await api_client.post(
            "/api/specialties",
            json={
                "code": "09.02.07",
                "name": "ИСиП",
                "department_id": dep_id,
            },
        )
    ).json()["id"]
    spec_other = (
        await api_client.post(
            "/api/specialties",
            json={
                "code": "09.02.06",
                "name": "СиСА",
                "department_id": dep_id,
            },
        )
    ).json()["id"]

    grp_id = (
        await api_client.post(
            "/api/groups",
            json={"name": "ИС-21", "specialty_id": spec_it, "admission_year": 2024},
        )
    ).json()["id"]

    teacher_id = (
        await api_client.post(
            "/api/teachers",
            json={
                "last_name": "Кузнецов",
                "first_name": "Дмитрий",
                "middle_name": "Андреевич",
                "position": "Преподаватель",
            },
        )
    ).json()["id"]

    disc_db = (
        await api_client.post(
            "/api/disciplines", json={"code": "ОП.04", "name": "Базы данных"}
        )
    ).json()["id"]
    disc_algo = (
        await api_client.post(
            "/api/disciplines", json={"code": "ОП.03", "name": "Алгоритмы"}
        )
    ).json()["id"]

    item_exam = (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_it,
                "discipline_id": disc_db,
                "semester": 1,
                "exam_type": "exam",
                "hours": 90,
            },
        )
    ).json()["id"]
    item_credit = (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_it,
                "discipline_id": disc_algo,
                "semester": 1,
                "exam_type": "credit",
                "hours": 72,
            },
        )
    ).json()["id"]
    item_other_spec = (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_other,
                "discipline_id": disc_db,
                "semester": 1,
                "exam_type": "exam",
                "hours": 60,
            },
        )
    ).json()["id"]

    st1 = (
        await api_client.post(
            "/api/students",
            json={
                "record_book_number": "24-101",
                "last_name": "Абрамов",
                "first_name": "Никита",
                "group_id": grp_id,
                "status": "active",
            },
        )
    ).json()["id"]
    st2 = (
        await api_client.post(
            "/api/students",
            json={
                "record_book_number": "24-102",
                "last_name": "Белова",
                "first_name": "Дарья",
                "group_id": grp_id,
                "status": "active",
            },
        )
    ).json()["id"]

    wrong_spec = await api_client.post(
        "/api/grades",
        json={
            "student_id": st1,
            "curriculum_item_id": item_other_spec,
            "teacher_id": teacher_id,
            "grade": "5",
            "exam_date": "2026-01-15",
        },
    )
    assert wrong_spec.status_code == 400

    bad_grade = await api_client.post(
        "/api/grades",
        json={
            "student_id": st1,
            "curriculum_item_id": item_credit,
            "teacher_id": teacher_id,
            "grade": "5",
            "exam_date": "2026-01-15",
        },
    )
    assert bad_grade.status_code == 422

    sheet_exam = await api_client.post(
        "/api/grades/sheet",
        json={
            "group_id": grp_id,
            "curriculum_item_id": item_exam,
            "teacher_id": teacher_id,
            "exam_date": "2026-01-16",
            "entries": [
                {"student_id": st1, "grade": "5", "attempt": 1},
                {"student_id": st2, "grade": "2", "attempt": 1},
            ],
        },
    )
    assert sheet_exam.status_code == 200
    assert len(sheet_exam.json()) == 2

    sheet_credit = await api_client.post(
        "/api/grades/sheet",
        json={
            "group_id": grp_id,
            "curriculum_item_id": item_credit,
            "teacher_id": teacher_id,
            "exam_date": "2026-01-18",
            "entries": [{"student_id": st1, "grade": "passed", "attempt": 1}],
        },
    )
    assert sheet_credit.status_code == 200

    ctx = await api_client.get(
        "/api/grades/sheet-context",
        params={"group_id": grp_id, "curriculum_item_id": item_exam},
    )
    assert ctx.status_code == 200
    ctx_students = {s["student_id"]: s for s in ctx.json()["students"]}
    assert ctx_students[st1]["latest_grade"] == "5"
    assert ctx_students[st2]["latest_grade"] == "2"

    retake = await api_client.post(
        "/api/grades",
        json={
            "student_id": st2,
            "curriculum_item_id": item_exam,
            "teacher_id": teacher_id,
            "grade": "4",
            "exam_date": "2026-02-01",
        },
    )
    assert retake.status_code == 201
    assert retake.json()["attempt"] == 2

    dash = (await api_client.get("/api/reports/dashboard")).json()
    assert dash["active_students_count"] == 2
    assert dash["average_gpa"] == 4.5
    assert dash["debts_count"] == 1

    gb2 = (await api_client.get(f"/api/reports/gradebook/{st2}")).json()
    assert gb2["average_gpa"] == 4.0
    assert gb2["debts_count"] == 0
    gb2_items = {it["curriculum_item_id"]: it for it in gb2["semesters"][0]["items"]}
    assert len(gb2_items[item_exam]["attempts"]) == 2
    assert gb2_items[item_exam]["effective_grade"] == "4"

    es = (
        await api_client.get(
            "/api/reports/exam-sheet",
            params={"group_id": grp_id, "curriculum_item_id": item_exam},
        )
    ).json()
    assert es["average_gpa"] == 4.5
    assert es["stats"]["5"] == 1
    assert es["stats"]["4"] == 1

    gs = (
        await api_client.get("/api/reports/group-summary", params={"group_id": grp_id})
    ).json()
    assert gs["average_gpa"] == 4.5
    assert gs["pass_rate_percent"] == 100.0
    assert gs["quality_rate_percent"] == 100.0

    debts = (await api_client.get("/api/reports/debts")).json()
    assert debts["total_debts"] == 1
    assert debts["items"][0]["student_id"] == st2
    assert debts["items"][0]["discipline_name"] == "Алгоритмы"

    deps_sum = (await api_client.get("/api/reports/departments-summary")).json()
    assert len(deps_sum["items"]) == 2

    xlsx_endpoints = [
        (f"/api/reports/gradebook/{st1}/export", {}),
        (
            "/api/reports/exam-sheet/export",
            {"group_id": grp_id, "curriculum_item_id": item_exam},
        ),
        ("/api/reports/group-summary/export", {"group_id": grp_id}),
        ("/api/reports/debts/export", {}),
        ("/api/reports/departments-summary/export", {}),
    ]
    for path, params in xlsx_endpoints:
        resp = await api_client.get(path, params=params)
        assert resp.status_code == 200, path
        assert (
            resp.headers["content-type"]
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        wb = load_workbook(BytesIO(resp.content))
        assert len(wb.sheetnames) >= 1

    rec_id = retake.json()["id"]
    upd_rec = await api_client.put(f"/api/grades/{rec_id}", json={"grade": "5"})
    assert upd_rec.status_code == 200
    assert upd_rec.json()["grade"] == "5"

    del_rec = await api_client.delete(f"/api/grades/{rec_id}")
    assert del_rec.status_code == 204
