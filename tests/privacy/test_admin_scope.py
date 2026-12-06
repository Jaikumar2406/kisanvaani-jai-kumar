"""P43: the admin runs the system but reads no farmer's private data (real Postgres).

Each test runs in a transaction that is rolled back. Skips when the database
is not reachable (see test_privacy_matrix.py).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from test_privacy_matrix import _connect, as_role

psycopg = pytest.importorskip("psycopg")

ROOT = Path(__file__).resolve().parents[2]
FARMER_TABLES = ("farmer.farmers", "farmer.orders", "farmer.loans", "farmer.ledger", "farmer.insurance_claims",
                 "farmer.storage_bookings", "farmer.subsidy_applications")


def _views():
    name = "kv_data_views"
    if name not in sys.modules:
        app_dir = ROOT / "services" / "data-service" / "app"
        spec = importlib.util.spec_from_file_location("kv_data_app", app_dir / "__init__.py",
                                                      submodule_search_locations=[str(app_dir)])
        package = importlib.util.module_from_spec(spec)
        sys.modules["kv_data_app"] = package
        spec.loader.exec_module(package)
        sys.modules[name] = importlib.import_module("kv_data_app.views")
    return sys.modules[name]


@pytest.fixture
def conn():
    connection = _connect()
    yield connection
    connection.rollback()
    connection.close()


@pytest.mark.parametrize("table", FARMER_TABLES)
def test_admin_reads_no_farmer_rows(conn, table):
    with as_role(conn, "admin", "S900"):
        assert int(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]) == 0


def test_overview_lists_staff_and_document_versions_but_only_counts_tickets(conn):
    conn.execute("INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status, context_snapshot) "
                 "VALUES ('F0036', 'crop_health', 'S13', 'en', 'open', '{\"question\": \"private words\"}')")
    with as_role(conn, "admin", "S900"):
        overview = _views().admin_overview(conn)
    assert {row["staff_id"] for row in overview["staff"]} >= {"S001", "S101", "S900"}
    current = {row["doc_id"]: row["is_current"] for row in overview["documents"]}
    assert current, "the seed loads the document register"
    superseded = [row for row in overview["documents"] if row["superseded_by"]]
    assert superseded and all(row["is_current"] is False for row in superseded)
    assert sum(row["count"] for row in overview["tickets"]) >= 1
    # No ticket text anywhere; farmer IDs only inside audit entries, which exist
    # precisely to say whose records someone opened.
    assert "private words" not in str(overview)
    assert "F0036" not in str({key: value for key, value in overview.items() if key != "audit"})


def test_farmers_record_safety_events_but_only_the_admin_reads_them(conn):
    views = _views()
    with as_role(conn, "farmer", "F0036"):
        views.record_safety_event(conn, "input", "S01", "BLOCK", "blocked", "en")
        assert int(conn.execute("SELECT count(*) FROM app.safety_events").fetchone()[0]) == 0
    with as_role(conn, "field_officer", "S008", district="Erode"):
        assert int(conn.execute("SELECT count(*) FROM app.safety_events").fetchone()[0]) == 0
    with as_role(conn, "admin", "S900"):
        recent = views.admin_overview(conn)["safety_events"]["recent"]
    assert recent[0]["rule_id"] == "S01" and recent[0]["detail_masked"] == "input:BLOCK:S01"


def test_no_identity_cannot_record_safety_events(conn):
    with as_role(conn, ""):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            _views().record_safety_event(conn, "input", "S01", "BLOCK", "blocked", "en")


class _Who:
    def __init__(self, user_id, role):
        self.user_id, self.role = user_id, role


def test_audit_entries_are_written_as_yourself_and_read_only_by_the_admin(conn):
    views = _views()
    with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
        views.audited(conn, _Who("S101", "expert"), "expert.view_farmer_records", "TKT-00001 F0036", {"ok": True})
        # Nobody can write an entry in someone else's name.
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            views.audited(conn, _Who("S103", "expert"), "expert.view_farmer_records", "TKT-00001 F0036", {"ok": True})
        assert int(conn.execute("SELECT count(*) FROM app.audit_log").fetchone()[0]) == 0
    with as_role(conn, "farmer", "F0036"):
        assert int(conn.execute("SELECT count(*) FROM app.audit_log").fetchone()[0]) == 0
    with as_role(conn, "admin", "S900"):
        recent = views.admin_overview(conn)["audit"]["recent"]
    assert (recent[0]["actor_id"], recent[0]["action"]) == ("S101", "expert.view_farmer_records")


def test_a_failed_lookup_writes_no_audit_entry(conn):
    with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
        assert _views().audited(conn, _Who("S101", "expert"), "expert.view_ticket", "TKT-99999", None) is None
    with as_role(conn, "admin", "S900"):
        written = conn.execute("SELECT count(*) FROM app.audit_log WHERE resource = 'TKT-99999'").fetchone()[0]
    assert int(written) == 0


def test_an_expert_sees_only_their_own_activity(conn):
    views = _views()
    with as_role(conn, "expert", "S101", domains="crop_health,inputs"):
        views.audited(conn, _Who("S101", "expert"), "expert.reply", "TKT-00001", {"ok": True})
    with as_role(conn, "expert", "S102", domains="crop_health,inputs"):
        views.audited(conn, _Who("S102", "expert"), "expert.resolve", "TKT-00002", {"ok": True})
        mine = views.my_expert_activity(conn)
    assert mine and all(row["resource"] != "TKT-00001" for row in mine)
    assert mine[0]["action"] == "expert.resolve"
    with as_role(conn, "farmer", "F0036"):
        assert conn.execute("SELECT count(*) FROM app.my_expert_activity()").fetchone()[0] == 0


def test_district_counts_are_numbers_for_the_admin_and_nothing_for_others(conn):
    with as_role(conn, "admin", "S900"):
        rows = _views().admin_overview(conn)["districts"]
    assert len(rows) == 8 and sum(row["farmers"] for row in rows) == 40
    assert set(rows[0]) == {"district", "farmers", "tickets", "open_tickets"}
    for role, user, district in (("farmer", "F0036", ""), ("field_officer", "S008", "Erode"), ("expert", "S101", "")):
        with as_role(conn, role, user, district=district):
            assert conn.execute("SELECT count(*) FROM app.admin_district_counts()").fetchone()[0] == 0


def test_names_are_private_to_their_owner(conn):
    views = _views()
    with as_role(conn, "farmer", "F0036"):
        views.set_my_name(conn, "F0036", "Meena")
        assert views.my_name(conn, "F0036") == "Meena"
        # Nobody can write or read someone else's name.
        with pytest.raises(psycopg.errors.InsufficientPrivilege), conn.transaction():
            views.set_my_name(conn, "F0001", "Not mine")
    with as_role(conn, "farmer", "F0001"):
        assert views.my_name(conn, "F0036") is None
    with as_role(conn, "admin", "S900"):
        assert views.my_name(conn, "F0036") is None
