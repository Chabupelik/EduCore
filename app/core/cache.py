from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import secrets
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager
from weakref import WeakValueDictionary

import redis.asyncio as redis
from fastapi import HTTPException, status
from pydantic import TypeAdapter
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger("educore_api")

CATALOG_NS = "catalog"
REPORTS_NS = "reports"

_RELEASE_LOCK_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
end
return 0
"""

# In-process per-key asyncio locks prevent intra-worker stampedes before touching Redis.
_local_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


def _get_local_lock(name: str) -> asyncio.Lock:
    lock = _local_locks.get(name)
    if lock is None:
        lock = asyncio.Lock()
        _local_locks[name] = lock
    return lock


def _stable_lock_id(key: str) -> int:
    digest = hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big", signed=False) & 0x7FFF_FFFF_FFFF_FFFF


async def pg_advisory_xact_lock(session: AsyncSession, key: str) -> None:
    """На PostgreSQL берёт транзакционный advisory lock до commit/rollback."""
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        lock_id = _stable_lock_id(key)
        await session.execute(
            text("SELECT pg_advisory_xact_lock(:lock_id)"),
            {"lock_id": lock_id},
        )


@asynccontextmanager
async def distributed_mutex(
    redis_client: redis.Redis | None,
    name: str,
    *,
    ttl_seconds: int = 10,
    wait_timeout: float = 5.0,
    fail_on_timeout: bool = True,
) -> AsyncGenerator[bool, None]:
    """Двухуровневый мьютекс: локальный asyncio.Lock + распределённый Redis SET NX EX."""
    local_lock = _get_local_lock(name)
    acquired_local = False
    try:
        await asyncio.wait_for(local_lock.acquire(), timeout=wait_timeout)
        acquired_local = True
    except TimeoutError as err:
        if fail_on_timeout:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Операция временно занята другим запросом, повторите попытку",
            ) from err
        yield False
        return

    lock_key = f"lock:{name}"
    owner = secrets.token_urlsafe(16)
    acquired_redis = False

    try:
        if redis_client is not None:
            deadline = time.monotonic() + wait_timeout
            delay = 0.015
            while True:
                try:
                    ok = await redis_client.set(
                        lock_key,
                        owner,
                        ex=ttl_seconds,
                        nx=True,
                    )
                    if ok:
                        acquired_redis = True
                        break
                except Exception as exc:
                    logger.warning("Redis mutex acquire fallback (%s): %s", name, exc)
                    break

                if time.monotonic() >= deadline:
                    if fail_on_timeout:
                        raise HTTPException(
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="Сервер занят параллельной операцией, повторите запрос",
                        )
                    yield False
                    return

                await asyncio.sleep(delay + random.uniform(0.0, 0.01))
                delay = min(delay * 1.5, 0.08)

        yield True
    finally:
        if acquired_redis and redis_client is not None:
            try:
                await redis_client.eval(_RELEASE_LOCK_LUA, 1, lock_key, owner)
            except Exception as exc:
                logger.warning("Redis mutex release warning (%s): %s", name, exc)
        if acquired_local:
            local_lock.release()


class VersionedCache:
    """Кеш на Redis с версионированием эпох и защитой от cache stampede."""

    def __init__(self, redis_client: redis.Redis | None) -> None:
        self.redis = redis_client

    @staticmethod
    def _epoch_key(namespace: str) -> str:
        return f"cache:ver:{namespace}"

    async def get_epoch(self, namespace: str) -> str:
        if self.redis is None:
            return "0"
        try:
            val = await self.redis.get(self._epoch_key(namespace))
            return str(val) if val is not None else "0"
        except Exception as exc:
            logger.warning("Redis cache epoch read failed (%s): %s", namespace, exc)
            return "0"

    async def invalidate(self, *namespaces: str) -> None:
        if self.redis is None or not namespaces:
            return
        try:
            async with self.redis.pipeline(transaction=True) as pipe:
                for ns in namespaces:
                    pipe.incr(self._epoch_key(ns))
                await pipe.execute()
        except Exception as exc:
            logger.warning("Redis cache invalidate failed (%s): %s", namespaces, exc)

    async def get_or_compute[T](
        self,
        *,
        namespace: str,
        subkey: str,
        ttl_seconds: int,
        adapter: TypeAdapter[T],
        compute: Callable[[], Awaitable[T]],
    ) -> T:
        if self.redis is None:
            return await compute()

        epoch = await self.get_epoch(namespace)
        full_key = f"cache:{namespace}:v{epoch}:{subkey}"

        try:
            cached_raw = await self.redis.get(full_key)
            if cached_raw is not None:
                return adapter.validate_json(cached_raw)
        except Exception as exc:
            logger.warning("Redis cache read failed (%s): %s", full_key, exc)
            return await compute()

        async with distributed_mutex(
            self.redis,
            f"cachefill:{full_key}",
            ttl_seconds=15,
            wait_timeout=4.0,
            fail_on_timeout=False,
        ):
            latest_epoch = await self.get_epoch(namespace)
            fill_key = f"cache:{namespace}:v{latest_epoch}:{subkey}"
            try:
                cached_raw = await self.redis.get(fill_key)
                if cached_raw is not None:
                    return adapter.validate_json(cached_raw)
            except Exception as exc:
                logger.warning("Redis cache recheck failed (%s): %s", fill_key, exc)

            value = await compute()

            try:
                after_epoch = await self.get_epoch(namespace)
                if after_epoch == latest_epoch:
                    payload = adapter.dump_json(value).decode("utf-8")
                    await self.redis.set(fill_key, payload, ex=ttl_seconds)
            except Exception as exc:
                logger.warning("Redis cache write failed (%s): %s", fill_key, exc)

            return value
