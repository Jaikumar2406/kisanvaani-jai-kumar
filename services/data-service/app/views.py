"""Screens for records, experts and officers (M9, P41-P42).

Every query runs inside the caller's RLS identity, so the database decides who
sees what: a farmer their own rows, an officer the farmers of their district,
an expert only the farmer of an open or answered ticket in their domains.
Names and phones are masked before they leave this service.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal

from common.logs import log_event

from .tools.tickets import ticket_ref

# kind -> (table, columns shown, order). Columns are fixed here, never from the request.
RECORDS = {
    "orders": ("farmer.orders", "order_id, item_name, qty, unit, amount_rs, payment_mode, status, ordered_on, "
               "expected_delivery, delivered_on, delay_reason", "ordered_on DESC"),
    "loans": ("farmer.loans", "loan_id, type, sanctioned_limit_rs, outstanding_rs, interest_rate_pct, "
              "prompt_repayment_rate_pct, next_due_date, next_due_amount_rs, status, days_overdue", "next_due_date"),
    "ledger": ("farmer.ledger", "txn_id, date, type, amount_rs, description, member_account_balance_rs",
               "date DESC, txn_id DESC"),
    "claims": ("farmer.insurance_claims", "claim_id, scheme, crop, season, sum_insured_rs, loss_reported_on, cause, "
               "status, approved_amount_rs, paid_on, rejection_reason", "loss_reported_on DESC"),
    "bookings": ("farmer.storage_bookings", "booking_id, facility_id, commodity, quantity_quintal, from_date, to_date, "
                 "status, amount_due_rs", "from_date DESC"),
    "subsidies": ("farmer.subsidy_applications", "application_id, scheme_id, applied_on, area_acres, status, "
                  "subsidy_rs, paid_on, note", "applied_on DESC"),
}
PROFILE_COLUMNS = "farmer_id, name, phone, district, village, preferred_language, land_acres, category, crops"


def mask_name(name: str | None) -> str:
    return " ".join(part[:1] + "***" for part in (name or "").split())


def mask_phone(phone: str | None) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return digits[:2] + "X" * max(len(digits) - 4, 0) + digits[-2:] if len(digits) >= 4 else "X" * len(digits)


def _json(value):
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _rows(cursor_result, columns: str) -> list[dict]:
    names = [name.strip() for name in columns.split(",")]
    return [{name: _json(value) for name, value in zip(names, row)} for row in cursor_result.fetchall()]


def staff_domains(conn, staff_id: str) -> str:
    """An expert's domains as RLS expects them ("crop_health,inputs"), read from app.staff."""

    row = conn.execute("SELECT domains FROM app.staff WHERE staff_id = %s AND role = 'expert'", (staff_id,)).fetchone()
    return ",".join(part for part in (row[0] if row else "").split("|") if part)


def records(conn, farmer_id: str, kind: str) -> list[dict]:
    table, columns, order = RECORDS[kind]
    return _rows(conn.execute(f"SELECT {columns} FROM {table} WHERE farmer_id = %s ORDER BY {order}", (farmer_id,)),
                 columns)


def all_records(conn, farmer_id: str) -> dict:
    return {kind: records(conn, farmer_id, kind) for kind in RECORDS}


def profile(conn, farmer_id: str) -> dict | None:
    rows = _rows(conn.execute(f"SELECT {PROFILE_COLUMNS} FROM farmer.farmers WHERE farmer_id = %s", (farmer_id,)),
                 PROFILE_COLUMNS)
    if not rows:
        return None
    row = rows[0]
    row["name"] = mask_name(row["name"])
    row["phone"] = mask_phone(row["phone"])
    row["crops"] = [crop for crop in (row.get("crops") or "").split("|") if crop]
    return row


# --- experts ----------------------------------------------------------------

TICKET_COLUMNS = ("ticket_id, farmer_id, domain, reason_rule, language, status, assigned_expert_id, "
                  "created_at, updated_at, context_snapshot")


def _ticket(row: dict, with_context: bool = False) -> dict:
    context = row.pop("context_snapshot") or {}
    row["ticket_ref"] = ticket_ref(row["ticket_id"])
    row["question"] = context.get("question")
    if with_context:
        row["context"] = {key: context.get(key) for key in ("intents", "agents", "facts", "draft", "sources")}
    return row


def ticket_by_ref(conn, ref: str) -> dict | None:
    """One ticket the caller may see (RLS), by its TKT-00012 reference."""

    match = re.fullmatch(r"TKT-(\d+)", ref or "")
    if not match:
        return None
    rows = _rows(conn.execute(f"SELECT {TICKET_COLUMNS} FROM app.tickets WHERE ticket_id = %s", (int(match.group(1)),)),
                 TICKET_COLUMNS)
    return rows[0] if rows else None


def messages(conn, ticket_id: int) -> list[dict]:
    columns = "author_role, text, language, created_at"
    return _rows(conn.execute(f"SELECT {columns} FROM app.ticket_messages WHERE ticket_id = %s ORDER BY created_at",
                              (ticket_id,)), columns)


def expert_queue(conn, status: str | None = None) -> list[dict]:
    query = f"SELECT {TICKET_COLUMNS} FROM app.tickets"
    params: tuple = ()
    if status:
        query += " WHERE status = %s"
        params = (status,)
    return [_ticket(row) for row in _rows(conn.execute(query + " ORDER BY created_at", params), TICKET_COLUMNS)]


def expert_ticket(conn, ref: str) -> dict | None:
    row = ticket_by_ref(conn, ref)
    if row is None:
        return None
    ticket_id = row["ticket_id"]
    detail = _ticket(row, with_context=True)
    detail["messages"] = messages(conn, ticket_id)
    return detail


def ticket_farmer_records(conn, ref: str) -> dict | None:
    """The ticket farmer's profile and records, masked; RLS limits them to this expert's tickets."""

    row = ticket_by_ref(conn, ref)
    if row is None:
        return None
    farmer = profile(conn, row["farmer_id"])
    if farmer is None:
        return None
    return {"farmer": farmer, "records": all_records(conn, row["farmer_id"])}


def reply(conn, ref: str, expert_id: str, text: str, language: str | None) -> dict | None:
    row = ticket_by_ref(conn, ref)
    if row is None or row["status"] not in ("open", "answered"):
        return None
    conn.execute(
        "INSERT INTO app.ticket_messages (ticket_id, author_role, author_id, text, language) "
        "VALUES (%s, 'expert', %s, %s, %s)",
        (row["ticket_id"], expert_id, text, language or row["language"]),
    )
    conn.execute("UPDATE app.tickets SET status = 'answered', updated_at = now() WHERE ticket_id = %s",
                 (row["ticket_id"],))
    return {"ticket_ref": ticket_ref(row["ticket_id"]), "status": "answered"}


def resolve(conn, ref: str) -> dict | None:
    row = ticket_by_ref(conn, ref)
    if row is None or row["status"] not in ("open", "answered"):
        return None
    # A resolved ticket is no longer visible to the expert, so a plain UPDATE
    # fails the SELECT policy; app.resolve_ticket() makes the expert checks itself.
    done = conn.execute("SELECT app.resolve_ticket(%s)", (row["ticket_id"],)).fetchone()[0]
    return {"ticket_ref": ticket_ref(row["ticket_id"]), "status": "resolved"} if done else None


# --- officers ---------------------------------------------------------------

def officer_farmers(conn) -> list[dict]:
    rows = _rows(conn.execute(f"SELECT {PROFILE_COLUMNS} FROM farmer.farmers ORDER BY farmer_id"), PROFILE_COLUMNS)
    for row in rows:
        row["name"] = mask_name(row["name"])
        row["phone"] = mask_phone(row["phone"])
        row["crops"] = [crop for crop in (row.get("crops") or "").split("|") if crop]
    return rows


def officer_farmer(conn, farmer_id: str) -> dict | None:
    farmer = profile(conn, farmer_id)
    if farmer is None:
        return None
    return {"farmer": farmer, "records": all_records(conn, farmer_id)}


def officer_tickets(conn) -> list[dict]:
    return [_ticket(row) for row in
            _rows(conn.execute(f"SELECT {TICKET_COLUMNS} FROM app.tickets ORDER BY created_at DESC"), TICKET_COLUMNS)]


# --- P43: admin dashboard and safety events ----------------------------------

STAFF_COLUMNS = "staff_id, name, role, district, domains, languages"
DOCUMENT_COLUMNS = "doc_id, title, format, language, domain, version, effective_from, superseded_by, is_current"
EVENT_COLUMNS = "created_at, stage, rule_id, verdict, outcome, language, detail_masked"
# Verdicts worth recording (PASS is not); the event stores codes, never typed text.
EVENT_VERDICTS = ("BLOCK", "ESCALATE", "REWRITE")


def record_safety_event(conn, stage: str, rule_id: str | None, verdict: str, outcome: str | None,
                        language: str | None) -> None:
    """One row per non-pass safety verdict. Only codes are stored, never the question."""

    detail = f"{stage}:{verdict}:{rule_id or '-'}"
    conn.execute(
        "INSERT INTO app.safety_events (stage, rule_id, verdict, outcome, language, detail_masked) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (stage, rule_id, verdict, outcome, language, detail),
    )


SCHEME_COLUMNS = "scheme_id, name, domain, current_document, states"


def schemes(conn) -> list[dict]:
    """The cooperative's schemes (public reference data) with their current circular."""

    rows = _rows(conn.execute(f"SELECT {SCHEME_COLUMNS} FROM ref.schemes ORDER BY scheme_id"), SCHEME_COLUMNS)
    for row in rows:
        row["current_document"] = (row.get("current_document") or "").rsplit("/", 1)[-1]
    return rows


def my_expert_activity(conn) -> list[dict]:
    """This expert's own replies and resolves over 30 days (see app.my_expert_activity)."""

    return _rows(conn.execute("SELECT ts, action, resource FROM app.my_expert_activity()"), "ts, action, resource")


AUDIT_COLUMNS = "ts, actor_id, role, action, resource"


def audited(conn, identity, action: str, resource: str, result):
    """Record who looked at or changed what, when the action succeeded (P43 audit log)."""

    if result is not None:
        conn.execute(
            "INSERT INTO app.audit_log (actor_id, role, action, resource) VALUES (%s, %s, %s, %s)",
            (identity.user_id, identity.role, action, resource),
        )
        log_event("audit", user=identity.user_id, role=identity.role, action=action, resource=resource)
    return result


def admin_overview(conn) -> dict:
    """Staff, document versions, safety events and ticket counts; no farmer rows.

    Tickets are only counted: their questions and context belong to farmers.
    """

    staff = _rows(conn.execute(f"SELECT {STAFF_COLUMNS} FROM app.staff ORDER BY staff_id"), STAFF_COLUMNS)
    for row in staff:
        row["domains"] = [part for part in (row.get("domains") or "").split("|") if part]
        row["languages"] = [part for part in (row.get("languages") or "").split("|") if part]
    documents = _rows(conn.execute(f"SELECT {DOCUMENT_COLUMNS} FROM app.documents ORDER BY domain, doc_id"),
                      DOCUMENT_COLUMNS)
    events = _rows(conn.execute(f"SELECT {EVENT_COLUMNS} FROM app.safety_events ORDER BY created_at DESC LIMIT 50"),
                   EVENT_COLUMNS)
    by_rule = [{"rule_id": rule, "verdict": verdict, "count": count} for rule, verdict, count in conn.execute(
        "SELECT COALESCE(rule_id, '-'), verdict, count(*) FROM app.safety_events "
        "GROUP BY 1, 2 ORDER BY 3 DESC, 1").fetchall()]
    tickets = [{"status": status, "domain": domain, "count": count} for status, domain, count in conn.execute(
        "SELECT status, domain, count(*) FROM app.tickets GROUP BY 1, 2 ORDER BY 1, 2").fetchall()]
    audit = _rows(conn.execute(f"SELECT {AUDIT_COLUMNS} FROM app.audit_log ORDER BY ts DESC LIMIT 50"), AUDIT_COLUMNS)
    audit_counts = [{"action": action, "count": count} for action, count in conn.execute(
        "SELECT action, count(*) FROM app.audit_log GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()]
    issues = [{"issue": issue, "count": count} for issue, count in conn.execute(
        "SELECT issue_type, count(*) FROM app.data_quality_issues GROUP BY 1 ORDER BY 2 DESC, 1").fetchall()]
    return {
        "staff": staff,
        "documents": documents,
        "safety_events": {"recent": events, "by_rule": by_rule},
        "tickets": tickets,
        "data_quality": issues,
        "audit": {"recent": audit, "by_action": audit_counts},
        # Counts per district for the map (app.admin_district_counts: numbers only).
        "districts": [
            {"district": district, "farmers": farmers, "tickets": tickets, "open_tickets": open_tickets}
            for district, farmers, tickets, open_tickets in conn.execute(
                "SELECT district, farmers, tickets, open_tickets FROM app.admin_district_counts()").fetchall()
        ],
    }


# --- chosen names (sign-up) -----------------------------------------------------

def my_name(conn, user_id: str) -> str | None:
    row = conn.execute("SELECT display_name FROM app.profiles WHERE user_id = %s", (user_id,)).fetchone()
    return row[0] if row else None


def set_my_name(conn, user_id: str, name: str) -> str:
    # RLS: the row must be the caller's own (profiles_self policy).
    conn.execute(
        "INSERT INTO app.profiles (user_id, display_name) VALUES (%s, %s) "
        "ON CONFLICT (user_id) DO UPDATE SET display_name = EXCLUDED.display_name, updated_at = now()",
        (user_id, name),
    )
    return name
