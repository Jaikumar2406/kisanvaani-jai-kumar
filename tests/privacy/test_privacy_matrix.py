"""CI-blocking privacy matrix against a real Postgres with RLS (P16).

The tests skip when the database is not reachable from the host. To run them
against Docker, point POSTGRES_HOST at the container IP (or publish 5432).
"""

from __future__ import annotations

import os
from contextlib import contextmanager

import pytest

psycopg = pytest.importorskip("psycopg")

CHILD_TABLES = [
    "farmer.orders",
    "farmer.loans",
    "farmer.ledger",
    "farmer.insurance_claims",
    "farmer.subsidy_applications",
    "farmer.storage_bookings",
]


def _connect():
    try:
        conn = psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB", "kisanvaani"),
            user=os.getenv("POSTGRES_USER", "kisanvaani"),
            password=os.getenv("POSTGRES_PASSWORD", "change_me_local"),
            connect_timeout=2,
        )
        conn.execute("SELECT 1 FROM farmer.farmers LIMIT 1")
        return conn
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"database not reachable or not seeded: {exc}")


@pytest.fixture(scope="module")
def conn():
    connection = _connect()
    yield connection
    connection.close()


@contextmanager
def as_role(conn, role, user_id="", district="", domains=""):
    conn.execute("SELECT set_config('app.role', %s, false)", (role,))
    conn.execute("SELECT set_config('app.user_id', %s, false)", (user_id,))
    conn.execute("SELECT set_config('app.district', %s, false)", (district,))
    conn.execute("SELECT set_config('app.domains', %s, false)", (domains,))
    conn.execute("SET ROLE kv_app")
    try:
        yield conn
    finally:
        conn.execute("RESET ROLE")


def _count(conn, table, where="", params=()):
    suffix = f" WHERE {where}" if where else ""
    return int(conn.execute(f"SELECT count(*) FROM {table}{suffix}", params).fetchone()[0])


def _two_farmers_with_rows(conn, table):
    rows = conn.execute(
        f"SELECT farmer_id, count(*) FROM {table} "
        "WHERE farmer_id IS NOT NULL GROUP BY farmer_id ORDER BY count(*) DESC LIMIT 2"
    ).fetchall()
    if len(rows) < 2:
        pytest.skip(f"{table} does not have two farmers in the seed")
    return str(rows[0][0]), str(rows[1][0])


@pytest.mark.parametrize("table", CHILD_TABLES)
def test_farmer_a_cannot_read_farmer_b_private_rows(conn, table):
    farmer_a, farmer_b = _two_farmers_with_rows(conn, table)
    with as_role(conn, "farmer", farmer_a):
        own = _count(conn, table, "farmer_id = %s", (farmer_a,))
        other = _count(conn, table, "farmer_id = %s", (farmer_b,))
        total = _count(conn, table)
    assert own > 0
    assert other == 0
    assert total == own


def test_farmer_a_cannot_read_farmer_b_profile(conn):
    with as_role(conn, "farmer", "F0001"):
        assert _count(conn, "farmer.farmers") == 1
        assert _count(conn, "farmer.farmers", "farmer_id = %s", ("F0002",)) == 0


def test_officer_of_one_district_cannot_read_another_district(conn):
    with as_role(conn, "field_officer", "S001", district="Indore"):
        assert _count(conn, "farmer.farmers") > 0
        assert _count(conn, "farmer.farmers", "district = %s", ("Ujjain",)) == 0
        assert _count(conn, "farmer.orders", "farmer_id = %s", ("F0002",)) == 0


def test_admin_cannot_read_farmer_tables(conn):
    with as_role(conn, "admin", "S900", district="ALL"):
        for table in ["farmer.farmers", *CHILD_TABLES]:
            assert _count(conn, table) == 0, table


@contextmanager
def without_live_tickets(conn):
    """Hide tickets the running app has opened (M7), then restore them.

    Expert access depends on open tickets, so these tests must not depend on
    what is in the database; the savepoint is always rolled back.
    """

    with conn.transaction(force_rollback=True):
        conn.execute("DELETE FROM app.tickets")
        yield conn


def test_expert_without_a_ticket_sees_no_private_rows(conn):
    with without_live_tickets(conn), as_role(conn, "expert", "S101", domains="crop_health,inputs"):
        assert _count(conn, "farmer.farmers") == 0
        assert _count(conn, "farmer.orders") == 0


def test_expert_with_open_ticket_sees_only_that_farmer(conn):
    with without_live_tickets(conn):
        _expert_with_open_ticket_sees_only_that_farmer(conn)


def _expert_with_open_ticket_sees_only_that_farmer(conn):
    ticket_id = conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status) "
        "VALUES ('F0001', 'crop_health', 'P16-test', 'en', 'open') RETURNING ticket_id"
    ).fetchone()[0]
    try:
        with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
            assert _count(conn, "farmer.farmers") == 1
            assert _count(conn, "farmer.farmers", "farmer_id = %s", ("F0002",)) == 0
            assert _count(conn, "farmer.orders", "farmer_id = %s", ("F0002",)) == 0
            assert _count(conn, "app.tickets", "ticket_id = %s", (ticket_id,)) == 1

        conn.execute("UPDATE app.tickets SET status = 'resolved' WHERE ticket_id = %s", (ticket_id,))
        with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
            assert _count(conn, "farmer.farmers") == 0
            assert _count(conn, "app.tickets", "ticket_id = %s", (ticket_id,)) == 0
    finally:
        conn.execute("DELETE FROM app.tickets WHERE ticket_id = %s", (ticket_id,))


def test_expert_sees_only_tickets_in_their_domains(conn):
    crop_ticket = conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status) "
        "VALUES ('F0001', 'crop_health', 'P16-domain', 'en', 'open') RETURNING ticket_id"
    ).fetchone()[0]
    finance_ticket = conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status) "
        "VALUES ('F0002', 'finance', 'P16-domain', 'en', 'open') RETURNING ticket_id"
    ).fetchone()[0]
    try:
        with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
            rows = conn.execute(
                "SELECT domain FROM app.tickets WHERE reason_rule = 'P16-domain'"
            ).fetchall()
        assert [row[0] for row in rows] == ["crop_health"]
    finally:
        conn.execute(
            "DELETE FROM app.tickets WHERE ticket_id IN (%s, %s)", (crop_ticket, finance_ticket)
        )
