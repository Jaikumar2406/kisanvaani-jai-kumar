"""Row-level security regression checks.

These need a reachable PostgreSQL and the seeded schema. When the database is
not reachable (e.g. host ports are intentionally unpublished) the tests skip;
verify manually with:

    docker compose exec -T postgres psql -U kisanvaani -d kisanvaani

then SET ROLE kv_app; SELECT set_config('app.role', '...', true); ...
"""

from __future__ import annotations

import os

import pytest

psycopg = pytest.importorskip("psycopg")


def _connect():
    try:
        return psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB", "kisanvaani"),
            user=os.getenv("POSTGRES_USER", "kisanvaani"),
            password=os.getenv("POSTGRES_PASSWORD", "change_me_local"),
            connect_timeout=2,
        )
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"database not reachable: {exc}")


@pytest.fixture(scope="module")
def conn():
    connection = _connect()
    yield connection
    connection.close()


def _count_as_app(conn, role: str, user_id: str, table: str) -> int:
    conn.execute("SELECT set_config('app.role', %s, false)", (role,))
    conn.execute("SELECT set_config('app.user_id', %s, false)", (user_id,))
    conn.execute("SET ROLE kv_app")
    try:
        row = conn.execute(f"SELECT count(*) FROM {table}").fetchone()
        return int(row[0])
    finally:
        conn.execute("RESET ROLE")


def test_no_identity_sees_no_private_rows(conn):
    conn.execute("SELECT set_config('app.role', '', false)")
    conn.execute("SELECT set_config('app.user_id', '', false)")
    conn.execute("SET ROLE kv_app")
    try:
        row = conn.execute("SELECT count(*) FROM farmer.orders").fetchone()
    finally:
        conn.execute("RESET ROLE")
    assert int(row[0]) == 0


def test_farmer_sees_only_own_orders(conn):
    farmer = conn.execute("SELECT farmer_id FROM farmer.farmers ORDER BY farmer_id LIMIT 1").fetchone()[0]
    expected = conn.execute(
        "SELECT count(*) FROM farmer.orders WHERE farmer_id = %s", (farmer,)
    ).fetchone()[0]
    seen = _count_as_app(conn, "farmer", farmer, "farmer.orders")
    assert seen == int(expected)
    assert seen > 0
