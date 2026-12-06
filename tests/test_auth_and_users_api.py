from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app.api.dependencies import require_internal_network
from app.db.redis_client import get_redis
from app.main import app
from tests.conftest import bootstrap_admin


@pytest.mark.asyncio
async def test_health_and_ready_endpoints(
    api_client: AsyncClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="educore_api"):
        health = await api_client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        ping = await api_client.get("/api/ping")
        assert ping.status_code == 200

        ready = await api_client.get("/ready")
        assert ready.status_code == 200
        assert ready.json()["data"] == {"postgres": "connected", "redis": "connected"}

    # Successful internal probes must not spam request logs
    assert '"GET /health" 200' not in caplog.text
    assert '"GET /api/ping" 200' not in caplog.text
    assert '"GET /ready" 200' not in caplog.text

    # External requests via proxy headers get 404 and ARE logged
    with caplog.at_level(logging.INFO, logger="educore_api"):
        ext_health = await api_client.get(
            "/health", headers={"X-Forwarded-For": "8.8.8.8"}
        )
        assert ext_health.status_code == 404

        ext_ping = await api_client.get("/api/ping", headers={"X-Real-IP": "1.2.3.4"})
        assert ext_ping.status_code == 404

        ext_ready = await api_client.get(
            "/ready", headers={"CF-Connecting-IP": "1.2.3.4"}
        )
        assert ext_ready.status_code == 404

    assert '"GET /health" 404' in caplog.text
    assert '"GET /api/ping" 404' in caplog.text
    assert '"GET /ready" 404' in caplog.text

    # Failing /ready (503) is still logged
    class BrokenRedis:
        async def ping(self) -> None:
            raise RuntimeError("redis down")

    prev_redis = app.dependency_overrides[get_redis]
    app.dependency_overrides[get_redis] = lambda: BrokenRedis()
    try:
        caplog.clear()
        with caplog.at_level(logging.INFO, logger="educore_api"):
            broken_ready = await api_client.get("/ready")
            assert broken_ready.status_code == 503
        assert '"GET /ready" 503' in caplog.text
    finally:
        app.dependency_overrides[get_redis] = prev_redis


def test_require_internal_network_rules() -> None:
    allowed = [
        SimpleNamespace(headers={}, client=SimpleNamespace(host="127.0.0.1")),
        SimpleNamespace(headers={}, client=SimpleNamespace(host="::1")),
        SimpleNamespace(headers={}, client=SimpleNamespace(host="172.30.0.1")),
        SimpleNamespace(headers={}, client=SimpleNamespace(host="::ffff:127.0.0.1")),
        SimpleNamespace(headers={}, client=SimpleNamespace(host="testclient")),
        SimpleNamespace(
            headers={"x-forwarded-for": "127.0.0.1, 172.18.0.2"},
            client=SimpleNamespace(host="172.18.0.1"),
        ),
    ]
    for req in allowed:
        require_internal_network(req)  # type: ignore[arg-type]

    blocked = [
        SimpleNamespace(
            headers={"cf-connecting-ip": "1.2.3.4"},
            client=SimpleNamespace(host="127.0.0.1"),
        ),
        SimpleNamespace(
            headers={"x-real-ip": "8.8.8.8"},
            client=SimpleNamespace(host="127.0.0.1"),
        ),
        SimpleNamespace(
            headers={"x-real-ip": "testclient"},
            client=SimpleNamespace(host="127.0.0.1"),
        ),
        SimpleNamespace(
            headers={"x-forwarded-for": "127.0.0.1, 8.8.8.8"},
            client=SimpleNamespace(host="127.0.0.1"),
        ),
        SimpleNamespace(
            headers={"x-forwarded-for": ""},
            client=SimpleNamespace(host="127.0.0.1"),
        ),
        SimpleNamespace(
            headers={},
            client=SimpleNamespace(host="::ffff:8.8.8.8"),
        ),
        SimpleNamespace(
            headers={},
            client=SimpleNamespace(host="0.0.0.0"),
        ),
        SimpleNamespace(
            headers={},
            client=SimpleNamespace(host="8.8.8.8"),
        ),
        SimpleNamespace(
            headers={},
            client=None,
        ),
    ]
    for req in blocked:
        with pytest.raises(HTTPException) as exc_info:
            require_internal_network(req)  # type: ignore[arg-type]
        assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_initial_setup_lockout_and_login_flow(api_client: AsyncClient) -> None:
    status_before = await api_client.get("/api/auth/setup-status")
    assert status_before.status_code == 200
    assert status_before.json() == {"needs_setup": True}

    me_unauth = await api_client.get("/api/auth/me")
    assert me_unauth.status_code == 401

    setup_data = await bootstrap_admin(
        api_client, username="chief", password="Secret123!"
    )
    assert setup_data["user"]["username"] == "chief"
    assert setup_data["user"]["role"] == "admin"

    status_after = await api_client.get("/api/auth/setup-status")
    assert status_after.json() == {"needs_setup": False}

    second_setup = await api_client.post(
        "/api/auth/setup",
        json={
            "username": "attacker",
            "password": "Password123!",
            "last_name": "Злой",
            "first_name": "Хакер",
        },
    )
    assert second_setup.status_code == 403

    me = await api_client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["username"] == "chief"
    assert "password_hash" not in me.json()

    # Change password with wrong current password -> 400
    bad_cp = await api_client.post(
        "/api/auth/change-password",
        json={"current_password": "WrongPassword", "new_password": "NewSecret123!"},
    )
    assert bad_cp.status_code == 400

    # Valid password change -> 204
    ok_cp = await api_client.post(
        "/api/auth/change-password",
        json={"current_password": "Secret123!", "new_password": "NewSecret123!"},
    )
    assert ok_cp.status_code == 204

    # Logout invalidates session
    logout = await api_client.post("/api/auth/logout")
    assert logout.status_code == 204
    assert (await api_client.get("/api/auth/me")).status_code == 401

    # Old password rejected, new password accepted
    old_login = await api_client.post(
        "/api/auth/login",
        json={"username": "chief", "password": "Secret123!"},
    )
    assert old_login.status_code == 401

    new_login = await api_client.post(
        "/api/auth/login",
        json={"username": "chief", "password": "NewSecret123!"},
    )
    assert new_login.status_code == 200
    assert (await api_client.get("/api/auth/me")).status_code == 200


@pytest.mark.asyncio
async def test_users_rbac_session_invalidation_and_audit_logs(
    api_client: AsyncClient,
) -> None:
    admin_session = await bootstrap_admin(api_client)
    admin_id = admin_session["user"]["id"]

    # Create staff & viewer users
    staff_res = await api_client.post(
        "/api/users",
        json={
            "username": "methodist",
            "password": "StaffPass123!",
            "last_name": "Соколова",
            "first_name": "Елена",
            "middle_name": "Викторовна",
            "role": "staff",
            "is_active": True,
        },
    )
    assert staff_res.status_code == 201
    staff_id = staff_res.json()["id"]

    dup_res = await api_client.post(
        "/api/users",
        json={
            "username": "methodist",
            "password": "StaffPass123!",
            "last_name": "Дубль",
            "first_name": "Иван",
            "role": "viewer",
            "is_active": True,
        },
    )
    assert dup_res.status_code == 409

    # Self-delete and demoting the last admin are forbidden
    self_del = await api_client.delete(f"/api/users/{admin_id}")
    assert self_del.status_code == 400
    self_demote = await api_client.put(
        f"/api/users/{admin_id}",
        json={"role": "staff"},
    )
    assert self_demote.status_code == 400

    # Separate client logs in as staff
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="https://testserver",
        headers={"Origin": "https://testserver"},
    ) as staff_client:
        login_staff = await staff_client.post(
            "/api/auth/login",
            json={"username": "methodist", "password": "StaffPass123!"},
        )
        assert login_staff.status_code == 200
        assert (await staff_client.get("/api/auth/me")).status_code == 200

        # Staff cannot access admin-only endpoints
        assert (await staff_client.get("/api/users")).status_code == 403
        assert (await staff_client.get("/api/audit-logs")).status_code == 403

        # Admin disables staff -> Redis sessions immediately invalidated
        disable_res = await api_client.put(
            f"/api/users/{staff_id}",
            json={"is_active": False},
        )
        assert disable_res.status_code == 200
        assert (await staff_client.get("/api/auth/me")).status_code == 401

    # Admin sees audit logs for setup, user creation and update
    logs_res = await api_client.get("/api/audit-logs")
    assert logs_res.status_code == 200
    logs_body = logs_res.json()
    assert logs_body["total"] >= 3
    actions = {item["action"] for item in logs_body["items"]}
    assert {"setup_admin", "create_user", "update_user"}.issubset(actions)
