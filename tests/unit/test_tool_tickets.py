"""Ticket tool helpers with a scripted connection (no database)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TICKETS_PATH = ROOT / "services" / "data-service" / "app" / "tools" / "tickets.py"


def _load():
    spec = importlib.util.spec_from_file_location("kv_tool_tickets", TICKETS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tickets = _load()

STAFF = [
    ("S101", "crop_health|inputs", "en|hi"),
    ("S102", "crop_health|inputs", "en|ta|te"),
    ("S103", "finance|schemes", "en|hi"),
    ("S104", "supply_chain|market", "en|hi"),
]


class _Result:
    def __init__(self, one=None, rows=None):
        self.one, self.rows = one, rows or []

    def fetchone(self):
        return self.one

    def fetchall(self):
        return self.rows


class _Conn:
    def __init__(self, existing=None):
        self.existing = existing
        self.calls: list[tuple[str, tuple]] = []

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if "FROM app.staff" in sql:
            return _Result(rows=STAFF)
        if sql.startswith("SELECT ticket_id"):
            return _Result(one=self.existing)
        if sql.startswith("INSERT INTO app.tickets"):
            return _Result(one=(7, "open"))
        raise AssertionError(sql)


def test_expert_by_domain_then_language():
    conn = _Conn()
    assert tickets.pick_expert(conn, "crop_health", "ta") == "S102"
    assert tickets.pick_expert(conn, "crop_health", "mr") == "S101"  # nobody speaks mr: first in domain
    assert tickets.pick_expert(conn, "finance", "hi") == "S103"
    assert tickets.pick_expert(conn, "weather", "en") is None


def test_phone_numbers_are_masked():
    assert tickets.mask_phones("call me on 9876543210 please") == "call me on 98XXXXXX10 please"
    assert tickets.mask_phones("order O90001 for 4 bags") == "order O90001 for 4 bags"


def test_create_ticket_inserts_masked_minimal_snapshot():
    conn = _Conn()
    result = tickets.create_ticket(
        conn, farmer_id="F0036", domain="crop_health", reason_rule="S12", language="en",
        question="turmeric spots, call 9876543210", context={"facts": [{"key": f"k{i}"} for i in range(30)]},
    )
    facts = {fact.key: fact.value for fact in result.facts}
    assert facts["ticket_id"] == "TKT-00007" and facts["status"] == "open" and facts["existing"] == "no"
    sql, params = conn.calls[-1]
    assert params[0] == "F0036" and params[4] == "S101"
    snapshot = params[5].obj
    assert snapshot["question"] == "turmeric spots, call 98XXXXXX10"
    assert len(snapshot["facts"]) == tickets.SNAPSHOT_FACTS


def test_same_open_question_reuses_the_ticket():
    conn = _Conn(existing=(3, "open", "crop_health", "S101"))
    result = tickets.create_ticket(conn, farmer_id="F0036", domain="crop_health", reason_rule="S12",
                                   language="en", question="turmeric spots")
    facts = {fact.key: fact.value for fact in result.facts}
    assert facts["ticket_id"] == "TKT-00003" and facts["existing"] == "yes"
    assert not any(sql.startswith("INSERT") for sql, _ in conn.calls)
