from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from tests.conftest import bootstrap_admin


@pytest.mark.asyncio
async def test_directories_students_curriculum_crud_and_restrict_delete(
    api_client: AsyncClient,
) -> None:
    await bootstrap_admin(api_client)

    # 1. Department
    dep_res = await api_client.post(
        "/api/departments",
        json={"name": "Отделение информационных технологий", "short_name": "ИТ"},
    )
    assert dep_res.status_code == 201
    dep_id = dep_res.json()["id"]

    # Duplicate department -> 409
    assert (
        await api_client.post(
            "/api/departments",
            json={"name": "Отделение информационных технологий"},
        )
    ).status_code == 409

    # 2. Specialty
    spec_res = await api_client.post(
        "/api/specialties",
        json={
            "code": "09.02.07",
            "name": "Информационные системы и программирование",
            "department_id": dep_id,
        },
    )
    assert spec_res.status_code == 201
    spec_id = spec_res.json()["id"]

    # ON DELETE RESTRICT on department with specialty
    assert (await api_client.delete(f"/api/departments/{dep_id}")).status_code == 409

    # 3. Group
    grp_res = await api_client.post(
        "/api/groups",
        json={"name": "37/2 пр", "specialty_id": spec_id, "admission_year": 2024},
    )
    assert grp_res.status_code == 201
    grp_id = grp_res.json()["id"]

    # 4. Teacher & Discipline & Curriculum
    teacher_res = await api_client.post(
        "/api/teachers",
        json={
            "last_name": "Волкова",
            "first_name": "Наталья",
            "middle_name": "Ивановна",
            "position": "Доцент",
        },
    )
    assert teacher_res.status_code == 201
    teacher_id = teacher_res.json()["id"]

    disc_res = await api_client.post(
        "/api/disciplines",
        json={"code": "ОП.04", "name": "Базы данных"},
    )
    assert disc_res.status_code == 201
    disc_id = disc_res.json()["id"]

    curr_res = await api_client.post(
        "/api/curriculum",
        json={
            "specialty_id": spec_id,
            "discipline_id": disc_id,
            "semester": 2,
            "exam_type": "exam",
            "hours": 90,
        },
    )
    assert curr_res.status_code == 201
    curr_id = curr_res.json()["id"]

    # Duplicate curriculum item -> 409
    assert (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_id,
                "discipline_id": disc_id,
                "semester": 2,
                "exam_type": "exam",
                "hours": 90,
            },
        )
    ).status_code == 409

    # 5. Student
    st_res = await api_client.post(
        "/api/students",
        json={
            "record_book_number": "24-0001",
            "last_name": "Постнов",
            "first_name": "Максим",
            "middle_name": "Дмитриевич",
            "group_id": grp_id,
            "status": "active",
        },
    )
    assert st_res.status_code == 201
    st_id = st_res.json()["id"]

    # Search filter by record book and FIO
    found = await api_client.get("/api/students", params={"search": "Постнов"})
    assert found.status_code == 200
    assert len(found.json()) == 1
    assert found.json()[0]["group_name"] == "37/2 пр"

    # Update student status
    upd = await api_client.put(
        f"/api/students/{st_id}",
        json={"middle_name": "Дмитриевич", "status": "active"},
    )
    assert upd.status_code == 200

    # Group students_count updated
    grps = await api_client.get("/api/groups", params={"department_id": dep_id})
    assert grps.status_code == 200
    assert grps.json()[0]["students_count"] == 1

    # Add grade to verify RESTRICT on student/teacher/curriculum deletion
    grd = await api_client.post(
        "/api/grades",
        json={
            "student_id": st_id,
            "curriculum_item_id": curr_id,
            "teacher_id": teacher_id,
            "grade": "5",
            "exam_date": "2026-06-20",
        },
    )
    assert grd.status_code == 201

    assert (await api_client.delete(f"/api/students/{st_id}")).status_code == 409
    assert (await api_client.delete(f"/api/teachers/{teacher_id}")).status_code == 409
    assert (await api_client.delete(f"/api/curriculum/{curr_id}")).status_code == 409


@pytest.mark.asyncio
async def test_viewer_role_is_read_only_for_academics(
    api_client: AsyncClient,
) -> None:
    await bootstrap_admin(api_client)
    await api_client.post(
        "/api/users",
        json={
            "username": "viewer1",
            "password": "ViewerPass123!",
            "last_name": "Наблюдатель",
            "first_name": "Иван",
            "role": "viewer",
            "is_active": True,
        },
    )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="https://testserver",
        headers={"Origin": "https://testserver"},
    ) as viewer_client:
        login = await viewer_client.post(
            "/api/auth/login",
            json={"username": "viewer1", "password": "ViewerPass123!"},
        )
        assert login.status_code == 200

        # Read allowed
        assert (await viewer_client.get("/api/departments")).status_code == 200
        assert (await viewer_client.get("/api/students")).status_code == 200
        assert (await viewer_client.get("/api/reports/dashboard")).status_code == 200

        # Write forbidden
        assert (
            await viewer_client.post(
                "/api/departments", json={"name": "Запрещённое отделение"}
            )
        ).status_code == 403
        assert (
            await viewer_client.post("/api/disciplines", json={"name": "Химия"})
        ).status_code == 403
