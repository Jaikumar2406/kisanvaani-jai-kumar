"""Database helpers for data-service.

Every private read runs inside `with_identity`, which sets the Postgres session
variables the RLS policies rely on. Identity must come from the verified JWT,
never from request bodies or the LLM.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import psycopg

from .config import Settings


def connect(settings: Settings) -> psycopg.Connection:
    return psycopg.connect(settings.dsn, autocommit=True)


@contextmanager
def with_identity(
    conn: psycopg.Connection,
    *,
    role: str,
    user_id: str,
    district: str | None = None,
    domains: str | None = None,
) -> Iterator[psycopg.Connection]:
    """Run a block inside one transaction with the caller's identity set."""
    with conn.transaction():
        conn.execute(
            "SELECT set_config('app.role', %s, true), "
            "set_config('app.user_id', %s, true), "
            "set_config('app.district', %s, true), "
            "set_config('app.domains', %s, true)",
            (role, user_id, district or "", domains or ""),
        )
        yield conn
