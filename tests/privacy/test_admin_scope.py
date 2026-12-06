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
    text = str(overview)
    assert "private words" not in text and "F0036" not in text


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
