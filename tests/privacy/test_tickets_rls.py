"""Ticket privacy (M7, P33) against a real Postgres with RLS.

A farmer opens tickets only for themselves and sees only their own; an expert
sees tickets only in their domain; ticket messages follow their ticket. Each
test runs in a transaction that is rolled back, so nothing is left behind.
Skips when the database is not reachable (see test_privacy_matrix.py).
"""

from __future__ import annotations

import pytest

from test_privacy_matrix import _connect, as_role

psycopg = pytest.importorskip("psycopg")


@pytest.fixture
def conn():
    connection = _connect()  # psycopg starts a transaction; it is rolled back below
    yield connection
    connection.rollback()
    connection.close()


def _insert(conn, farmer_id, domain="crop_health"):
    return conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status) "
        "VALUES (%s, %s, 'S12', 'en', 'open') RETURNING ticket_id",
        (farmer_id, domain),
    ).fetchone()[0]


def test_farmer_opens_and_sees_only_own_ticket(conn):
    with as_role(conn, "farmer", "F0001"):
        own = _insert(conn, "F0001")
        visible = [row[0] for row in conn.execute("SELECT ticket_id FROM app.tickets").fetchall()]
    assert own in visible
    with as_role(conn, "farmer", "F0002"):
        other_view = [row[0] for row in conn.execute("SELECT ticket_id FROM app.tickets").fetchall()]
    assert own not in other_view


def test_farmer_cannot_open_a_ticket_for_someone_else(conn):
    with as_role(conn, "farmer", "F0001"):
        # A savepoint keeps the outer transaction usable after the denied insert.
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            _insert(conn, "F0002")


def test_staff_cannot_open_farmer_tickets(conn):
    with as_role(conn, "field_officer", "S001", district="Indore"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            _insert(conn, "F0001")


def test_expert_sees_only_their_domain_and_messages_follow(conn):
    with as_role(conn, "farmer", "F0001"):
        crop = _insert(conn, "F0001", "crop_health")
        money = _insert(conn, "F0001", "finance")
    conn.execute(
        "INSERT INTO app.ticket_messages (ticket_id, author_role, author_id, text) VALUES (%s, 'expert', 'S103', 'reply')",
        (money,),
    )
    with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
        tickets = {row[0] for row in conn.execute("SELECT ticket_id FROM app.tickets").fetchall()}
        messages = conn.execute("SELECT count(*) FROM app.ticket_messages WHERE ticket_id = %s", (money,)).fetchone()[0]
    assert crop in tickets and money not in tickets
    assert messages == 0
