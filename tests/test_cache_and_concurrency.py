from __future__ import annotations

import asyncio
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import TypeAdapter

from app.core.cache import VersionedCache, distributed_mutex
from app.main import app
from tests.conftest import FakeAsyncRedis, bootstrap_admin


@pytest.mark.asyncio
async def test_versioned_cache_stampede_protection() -> None:
    fake_redis = FakeAsyncRedis()
    cache = VersionedCache(fake_redis)  # type: ignore[arg-type]
    adapter = TypeAdapter(dict[str, int])

    compute_calls = 0

    async def expensive_compute() -> dict[str, int]:
        nonlocal compute_calls
        compute_calls += 1
        await asyncio.sleep(0.03)
        return {"value": compute_calls}

    # 10 concurrent misses should collapse into a single compute() call via mutex + double-check.
    results = await asyncio.gather(
        *[
            cache.get_or_compute(
                namespace="reports",
                subkey="stampede",
                ttl_seconds=60,
                adapter=adapter,
                compute=expensive_compute,
            )
            for _ in range(10)
        ]
    )
    assert compute_calls == 1
    assert all(res == {"value": 1} for res in results)

    # Next read hits Redis without acquiring compute().
    cached = await cache.get_or_compute(
        namespace="reports",
        subkey="stampede",
        ttl_seconds=60,
        adapter=adapter,
        compute=expensive_compute,
    )
    assert cached == {"value": 1}
    assert compute_calls == 1

    # Epoch invalidation advances version cleanly without scanning keys.
    await cache.invalidate("reports")
    fresh = await cache.get_or_compute(
        namespace="reports",
        subkey="stampede",
        ttl_seconds=60,
        adapter=adapter,
        compute=expensive_compute,
    )
    assert fresh == {"value": 2}
    assert compute_calls == 2


@pytest.mark.asyncio
async def test_distributed_mutex_serializes_access_and_preserves_owner() -> None:
    fake_redis = FakeAsyncRedis()
    active_inside = 0
    max_concurrent = 0

    async def worker() -> None:
        nonlocal active_inside, max_concurrent
        async with distributed_mutex(fake_redis, "critical_section"):  # type: ignore[arg-type]
            active_inside += 1
            max_concurrent = max(max_concurrent, active_inside)
            await asyncio.sleep(0.01)
            active_inside -= 1

    await asyncio.gather(*[worker() for _ in range(6)])
    assert max_concurrent == 1
    assert "lock:critical_section" not in fake_redis.kv

    # Foreign token cannot unlock another holder's mutex.
    await fake_redis.set("lock:owned", "real-owner", ex=10, nx=True)
    deleted_by_stranger = await fake_redis.eval("lua", 1, "lock:owned", "stranger")
    assert deleted_by_stranger == 0
    assert fake_redis.kv.get("lock:owned") == "real-owner"


@pytest.mark.asyncio
async def test_catalog_and_dashboard_cache_invalidation_via_api(
    api_client: AsyncClient,
    fake_redis: FakeAsyncRedis,
) -> None:
    await bootstrap_admin(api_client)

    dep_id = (
        await api_client.post(
            "/api/departments", json={"name": "ИТ-отделение", "short_name": "ИТ"}
        )
    ).json()["id"]
    spec_id = (
        await api_client.post(
            "/api/specialties",
            json={"code": "09.02.07", "name": "ИСиП", "department_id": dep_id},
        )
    ).json()["id"]
    grp_id = (
        await api_client.post(
            "/api/groups",
            json={"name": "37/2 пр", "specialty_id": spec_id, "admission_year": 2024},
        )
    ).json()["id"]
    teacher_id = (
        await api_client.post(
            "/api/teachers",
            json={"last_name": "Иванов", "first_name": "Иван"},
        )
    ).json()["id"]
    disc_id = (
        await api_client.post(
            "/api/disciplines", json={"code": "ОП.04", "name": "Базы данных"}
        )
    ).json()["id"]
    curr_id = (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_id,
                "discipline_id": disc_id,
                "semester": 1,
                "exam_type": "exam",
                "hours": 72,
            },
        )
    ).json()["id"]
    st1 = (
        await api_client.post(
            "/api/students",
            json={
                "record_book_number": "24-501",
                "last_name": "Петров",
                "first_name": "Павел",
                "group_id": grp_id,
                "status": "active",
            },
        )
    ).json()["id"]

    # Populate catalog & report caches.
    deps_res = await api_client.get("/api/departments")
    assert deps_res.status_code == 200
    grps_res = await api_client.get("/api/groups")
    assert grps_res.json()[0]["students_count"] == 1
    dash_res = await api_client.get("/api/reports/dashboard")
    assert dash_res.json()["active_students_count"] == 1
    assert any(k.startswith("cache:catalog:") for k in fake_redis.kv)
    assert any(k.startswith("cache:reports:") for k in fake_redis.kv)

    # Creating a second student must invalidate both catalog groups count and dashboard.
    await api_client.post(
        "/api/students",
        json={
            "record_book_number": "24-502",
            "last_name": "Сидоров",
            "first_name": "Семён",
            "group_id": grp_id,
            "status": "active",
        },
    )
    grps_after = await api_client.get("/api/groups")
    assert grps_after.json()[0]["students_count"] == 2
    dash_after_st = await api_client.get("/api/reports/dashboard")
    assert dash_after_st.json()["active_students_count"] == 2

    # Posting a grade must invalidate dashboard GPA & report caches immediately.
    await api_client.post(
        "/api/grades",
        json={
            "student_id": st1,
            "curriculum_item_id": curr_id,
            "teacher_id": teacher_id,
            "grade": "5",
            "exam_date": "2026-06-15",
        },
    )
    dash_after_grade = await api_client.get("/api/reports/dashboard")
    assert dash_after_grade.json()["average_gpa"] == 5.0


@pytest.mark.asyncio
async def test_concurrent_setup_admin_and_auto_attempt_mutex(
    api_client: AsyncClient,
) -> None:
    async def try_setup(username: str) -> Any:
        return await api_client.post(
            "/api/auth/setup",
            json={
                "username": username,
                "password": "StrongPassword123!",
                "last_name": "Тестов",
                "first_name": "Админ",
            },
        )

    setup_responses = await asyncio.gather(try_setup("admin_a"), try_setup("admin_b"))
    codes = sorted(r.status_code for r in setup_responses)
    assert codes == [201, 403]

    # Log in as whichever admin won the race and verify auto-attempt concurrency.
    winner_username = "admin_a" if setup_responses[0].status_code == 201 else "admin_b"
    login_res = await api_client.post(
        "/api/auth/login",
        json={"username": winner_username, "password": "StrongPassword123!"},
    )
    assert login_res.status_code == 200

    dep_id = (
        await api_client.post("/api/departments", json={"name": "Физмат"})
    ).json()["id"]
    spec_id = (
        await api_client.post(
            "/api/specialties",
            json={"code": "09.02.01", "name": "КС", "department_id": dep_id},
        )
    ).json()["id"]
    grp_id = (
        await api_client.post(
            "/api/groups",
            json={"name": "КС-11", "specialty_id": spec_id, "admission_year": 2025},
        )
    ).json()["id"]
    teacher_id = (
        await api_client.post(
            "/api/teachers", json={"last_name": "Препод", "first_name": "Первый"}
        )
    ).json()["id"]
    disc_id = (
        await api_client.post("/api/disciplines", json={"code": "ОП.01", "name": "ОС"})
    ).json()["id"]
    curr_id = (
        await api_client.post(
            "/api/curriculum",
            json={
                "specialty_id": spec_id,
                "discipline_id": disc_id,
                "semester": 1,
                "exam_type": "exam",
                "hours": 64,
            },
        )
    ).json()["id"]
    st_id = (
        await api_client.post(
            "/api/students",
            json={
                "record_book_number": "25-001",
                "last_name": "Студент",
                "first_name": "Один",
                "group_id": grp_id,
                "status": "active",
            },
        )
    ).json()["id"]

    # Two concurrent grade submissions without explicit attempt serialize cleanly to attempt 1 & 2.
    g1, g2 = await asyncio.gather(
        api_client.post(
            "/api/grades",
            json={
                "student_id": st_id,
                "curriculum_item_id": curr_id,
                "teacher_id": teacher_id,
                "grade": "2",
                "exam_date": "2026-01-15",
            },
        ),
        api_client.post(
            "/api/grades",
            json={
                "student_id": st_id,
                "curriculum_item_id": curr_id,
                "teacher_id": teacher_id,
                "grade": "4",
                "exam_date": "2026-01-20",
            },
        ),
    )
    assert g1.status_code == 201
    assert g2.status_code == 201
    assert sorted([g1.json()["attempt"], g2.json()["attempt"]]) == [1, 2]


@pytest.mark.asyncio
async def test_concurrent_last_admin_demotion_is_serialized(
    api_client: AsyncClient,
) -> None:
    setup = await bootstrap_admin(
        api_client, username="chief1", password="ChiefPass123!"
    )
    chief1_id = setup["user"]["id"]

    chief2_res = await api_client.post(
        "/api/users",
        json={
            "username": "chief2",
            "password": "ChiefPass123!",
            "last_name": "Второй",
            "first_name": "Админ",
            "role": "admin",
            "is_active": True,
        },
    )
    assert chief2_res.status_code == 201
    chief2_id = chief2_res.json()["id"]

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="https://testserver",
        headers={"Origin": "https://testserver"},
    ) as chief2_client:
        login2 = await chief2_client.post(
            "/api/auth/login",
            json={"username": "chief2", "password": "ChiefPass123!"},
        )
        assert login2.status_code == 200

        # Both admins attempt to demote each other concurrently; mutex ensures 1 survives.
        r1, r2 = await asyncio.gather(
            api_client.put(f"/api/users/{chief2_id}", json={"role": "staff"}),
            chief2_client.put(f"/api/users/{chief1_id}", json={"role": "staff"}),
        )
        assert sorted([r1.status_code, r2.status_code]) == [200, 400]
