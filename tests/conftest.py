from __future__ import annotations

from collections.abc import AsyncGenerator
from dataclasses import dataclass, field
from typing import Any

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.db.database import get_db
from app.db.redis_client import get_redis
from app.main import app
from app.models import Base


class FakeRedisPipeline:
    """Минимальная имитация Redis pipeline для тестирования сессий и rate-limit."""

    def __init__(self, store: FakeAsyncRedis) -> None:
        self._store = store
        self._ops: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    async def __aenter__(self) -> FakeRedisPipeline:
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._ops.append(("set", (key, value), {"ex": ex}))

    def delete(self, *keys: str) -> None:
        self._ops.append(("delete", keys, {}))

    def sadd(self, key: str, *values: str) -> None:
        self._ops.append(("sadd", (key, *values), {}))

    def srem(self, key: str, *values: str) -> None:
        self._ops.append(("srem", (key, *values), {}))

    def expire(self, key: str, seconds: int, nx: bool = False) -> None:
        self._ops.append(("expire", (key, seconds), {"nx": nx}))

    def incr(self, key: str) -> None:
        self._ops.append(("incr", (key,), {}))

    async def execute(self) -> list[Any]:
        results: list[Any] = []
        for op, args, kwargs in self._ops:
            fn = getattr(self._store, op)
            results.append(await fn(*args, **kwargs))
        self._ops.clear()
        return results


@dataclass
class FakeAsyncRedis:
    """In-memory имитация асинхронного клиента Redis для изолированных тестов."""

    kv: dict[str, str] = field(default_factory=dict)
    sets: dict[str, set[str]] = field(default_factory=dict)
    ttls: dict[str, int] = field(default_factory=dict)

    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None

    async def get(self, key: str) -> str | None:
        return self.kv.get(key)

    async def set(
        self,
        key: str,
        value: str,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool:
        if nx and key in self.kv:
            return False
        self.kv[key] = value
        if ex is not None:
            self.ttls[key] = ex
        return True

    async def eval(
        self,
        script: str,
        numkeys: int,
        *keys_and_args: Any,
    ) -> int:
        _ = script
        if numkeys == 1 and len(keys_and_args) >= 2:
            lock_key = str(keys_and_args[0])
            owner = str(keys_and_args[1])
            if self.kv.get(lock_key) == owner:
                del self.kv[lock_key]
                self.ttls.pop(lock_key, None)
                return 1
            return 0
        return 0

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            if key in self.kv:
                del self.kv[key]
                removed += 1
            if key in self.sets:
                del self.sets[key]
                removed += 1
            self.ttls.pop(key, None)
        return removed

    async def sadd(self, key: str, *values: str) -> int:
        bucket = self.sets.setdefault(key, set())
        before = len(bucket)
        bucket.update(values)
        return len(bucket) - before

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))

    async def srem(self, key: str, *values: str) -> int:
        bucket = self.sets.get(key)
        if not bucket:
            return 0
        removed = 0
        for v in values:
            if v in bucket:
                bucket.remove(v)
                removed += 1
        return removed

    async def expire(self, key: str, seconds: int, nx: bool = False) -> bool:
        if nx and key in self.ttls:
            return False
        self.ttls[key] = seconds
        return True

    async def incr(self, key: str) -> int:
        val = int(self.kv.get(key, "0")) + 1
        self.kv[key] = str(val)
        return val

    def pipeline(self, transaction: bool = True) -> FakeRedisPipeline:
        _ = transaction
        return FakeRedisPipeline(self)


@pytest_asyncio.fixture
async def db_engine() -> AsyncGenerator[AsyncEngine, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_fks(dbapi_conn: Any, _conn_record: Any) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine
    await engine.dispose()


@pytest.fixture
def fake_redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest_asyncio.fixture
async def api_client(
    db_engine: AsyncEngine,
    fake_redis: FakeAsyncRedis,
) -> AsyncGenerator[AsyncClient, None]:
    session_maker = async_sessionmaker(
        bind=db_engine,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_maker() as session:
            yield session

    async def override_get_redis() -> AsyncGenerator[FakeAsyncRedis, None]:
        yield fake_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis

    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        headers={"Origin": "https://testserver"},
    ) as client:
        yield client

    app.dependency_overrides.clear()


async def bootstrap_admin(
    client: AsyncClient,
    *,
    username: str = "admin",
    password: str = "AdminPass123!",
) -> dict[str, Any]:
    res = await client.post(
        "/api/auth/setup",
        json={
            "username": username,
            "password": password,
            "last_name": "Администратор",
            "first_name": "Главный",
            "middle_name": None,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()
