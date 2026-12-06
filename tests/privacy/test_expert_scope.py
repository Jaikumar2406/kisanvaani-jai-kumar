"""P41: experts act only on tickets in their own domains, against a real Postgres.

Each test runs in a transaction that is rolled back, and hides tickets the
running app has opened, so it holds whatever the database contains.
Skips when the database is not reachable (see test_privacy_matrix.py).
"""

from __future__ import annotations

import pytest

from test_privacy_matrix import _connect, as_role

psycopg = pytest.importorskip("psycopg")

CROP_EXPERT = ("S101", "crop_health,inputs")
MONEY_EXPERT = ("S103", "finance,schemes")


@pytest.fixture
def conn():
    connection = _connect()
    connection.execute("DELETE FROM app.tickets")  # inside the transaction; rolled back below
    yield connection
    connection.rollback()
    connection.close()


def _ticket(conn, farmer_id="F0036", domain="crop_health"):
    return conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status) "
        "VALUES (%s, %s, 'S12', 'en', 'open') RETURNING ticket_id",
        (farmer_id, domain),
    ).fetchone()[0]


def _reply(conn, ticket_id, author="S101"):
    conn.execute(
        "INSERT INTO app.ticket_messages (ticket_id, author_role, author_id, text) VALUES (%s, 'expert', %s, 'ok')",
        (ticket_id, author),
    )


def test_expert_replies_and_answers_only_own_domain(conn):
    crop = _ticket(conn)
    with as_role(conn, "expert", CROP_EXPERT[0], domains=CROP_EXPERT[1]):
        _reply(conn, crop)
        updated = conn.execute("UPDATE app.tickets SET status = 'answered' WHERE ticket_id = %s", (crop,)).rowcount
    assert updated == 1

    money = _ticket(conn, domain="finance")
    with as_role(conn, "expert", CROP_EXPERT[0], domains=CROP_EXPERT[1]):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            _reply(conn, money)
        hidden = conn.execute("UPDATE app.tickets SET status = 'answered' WHERE ticket_id = %s", (money,)).rowcount
    assert hidden == 0


def test_expert_cannot_reply_as_someone_else(conn):
    crop = _ticket(conn)
    with as_role(conn, "expert", CROP_EXPERT[0], domains=CROP_EXPERT[1]):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            _reply(conn, crop, author="S102")


def test_farmers_and_officers_cannot_reply(conn):
    crop = _ticket(conn)
    for role, user, district in (("farmer", "F0036", ""), ("field_officer", "S008", "Erode")):
        with as_role(conn, role, user, district=district):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
                conn.execute(
                    "INSERT INTO app.ticket_messages (ticket_id, author_role, author_id, text) "
                    "VALUES (%s, 'expert', %s, 'x')",
                    (crop, user),
                )


def test_resolve_only_in_domain_and_then_access_ends(conn):
    crop = _ticket(conn)
    money = _ticket(conn, domain="finance")
    with as_role(conn, "expert", CROP_EXPERT[0], domains=CROP_EXPERT[1]):
        assert conn.execute("SELECT app.resolve_ticket(%s)", (money,)).fetchone()[0] is False
        assert conn.execute("SELECT count(*) FROM farmer.loans WHERE farmer_id = 'F0036'").fetchone()[0] > 0
        assert conn.execute("SELECT app.resolve_ticket(%s)", (crop,)).fetchone()[0] is True
        assert conn.execute("SELECT count(*) FROM farmer.loans WHERE farmer_id = 'F0036'").fetchone()[0] == 0
        assert conn.execute("SELECT count(*) FROM app.tickets WHERE ticket_id = %s", (crop,)).fetchone()[0] == 0
    assert conn.execute("SELECT status FROM app.tickets WHERE ticket_id = %s", (money,)).fetchone()[0] == "open"


def test_resolve_function_refuses_non_experts(conn):
    crop = _ticket(conn)
    with as_role(conn, "farmer", "F0036"):
        assert conn.execute("SELECT app.resolve_ticket(%s)", (crop,)).fetchone()[0] is False
    with as_role(conn, "admin", "S900"):
        assert conn.execute("SELECT app.resolve_ticket(%s)", (crop,)).fetchone()[0] is False
    assert conn.execute("SELECT status FROM app.tickets WHERE ticket_id = %s", (crop,)).fetchone()[0] == "open"


def test_expert_reads_only_the_ticket_farmer(conn):
    _ticket(conn, farmer_id="F0036")
    with as_role(conn, "expert", CROP_EXPERT[0], domains=CROP_EXPERT[1]):
        farmers = [row[0] for row in conn.execute("SELECT farmer_id FROM farmer.farmers").fetchall()]
    assert farmers == ["F0036"]
    with as_role(conn, "expert", MONEY_EXPERT[0], domains=MONEY_EXPERT[1]):
        assert conn.execute("SELECT count(*) FROM farmer.farmers").fetchone()[0] == 0
