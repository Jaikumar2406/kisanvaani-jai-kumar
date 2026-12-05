"""Dependency health checks for Postgres and Redis.

The blocking client calls are pushed onto a thread so the FastAPI event loop
stays free. Any connection error simply reports the dependency as down.
"""

from __future__ import annotations

import asyncio

import psycopg
import redis

from .config import Settings


def _check_postgres(settings: Settings) -> bool:
    try:
        with psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            dbname=settings.postgres_db,
            user=settings.postgres_user,
            password=settings.postgres_password,
            connect_timeout=3,
        ) as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:  # noqa: BLE001 - any failure means "down"
        return False


def _check_redis(settings: Settings) -> bool:
    try:
        client = redis.Redis.from_url(
            settings.redis_url, socket_connect_timeout=3, socket_timeout=3
        )
        return bool(client.ping())
    except Exception:  # noqa: BLE001
        return False


async def check_postgres(settings: Settings) -> bool:
    return await asyncio.to_thread(_check_postgres, settings)


async def check_redis(settings: Settings) -> bool:
    return await asyncio.to_thread(_check_redis, settings)
