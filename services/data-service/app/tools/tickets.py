"""Escalation tickets (M7, P33). RLS decides who may open and read them.

A ticket goes to an expert whose `domains` include the ticket domain, preferring
one who speaks the farmer's language (staff.csv). The context snapshot is
minimal and masked: the question with phone numbers hidden, the rule that fired
and the facts the agents had.
"""

from __future__ import annotations

import re

from psycopg.types.json import Jsonb

from common.models import Fact, Source, ToolResult

PHONE = re.compile(r"(\+?\d[\d\s-]{8,}\d)")
SNAPSHOT_FACTS = 20


def mask_phones(text: str) -> str:
    def _mask(match: re.Match) -> str:
        digits = re.sub(r"\D", "", match.group(0))
        return digits[:2] + "X" * max(len(digits) - 4, 0) + digits[-2:] if len(digits) >= 10 else match.group(0)

    return PHONE.sub(_mask, text or "")


def ticket_ref(ticket_id: int) -> str:
    return f"TKT-{int(ticket_id):05d}"


def pick_expert(conn, domain: str, language: str | None) -> str | None:
    rows = conn.execute(
        "SELECT staff_id, domains, languages FROM app.staff WHERE role = 'expert' ORDER BY staff_id"
    ).fetchall()
    candidates = [row for row in rows if domain in (row[1] or "").split("|")]
    for staff_id, _domains, languages in candidates:
        if language and language in (languages or "").split("|"):
            return staff_id
    return candidates[0][0] if candidates else None


def _result(ticket_id: int, status: str, domain: str, expert: str | None, existing: bool) -> ToolResult:
    facts = [
        Fact(key="ticket_id", value=ticket_ref(ticket_id)),
        Fact(key="status", value=status),
        Fact(key="domain", value=domain),
        Fact(key="assigned", value="expert" if expert else "unassigned"),
        Fact(key="existing", value="yes" if existing else "no"),
    ]
    return ToolResult(facts=facts, sources=[Source(type="table", name="tickets", file="tickets")], status="ok")


def create_ticket(
    conn,
    *,
    farmer_id: str,
    domain: str,
    reason_rule: str,
    language: str | None,
    question: str,
    context: dict | None = None,
) -> ToolResult:
    question = mask_phones(question)
    # Asking the same thing twice should not open a second ticket.
    existing = conn.execute(
        "SELECT ticket_id, status, domain, assigned_expert_id FROM app.tickets "
        "WHERE farmer_id = %s AND status IN ('open', 'answered') "
        "AND context_snapshot->>'question' = %s ORDER BY ticket_id DESC LIMIT 1",
        (farmer_id, question),
    ).fetchone()
    if existing:
        return _result(existing[0], existing[1], existing[2], existing[3], existing=True)

    expert = pick_expert(conn, domain, language)
    context = dict(context or {})
    context["facts"] = list(context.get("facts") or [])[:SNAPSHOT_FACTS]
    snapshot = {"question": question, "language": language, "reason_rule": reason_rule, **context}
    row = conn.execute(
        "INSERT INTO app.tickets (farmer_id, domain, reason_rule, language, status, "
        "assigned_expert_id, context_snapshot, updated_at) "
        "VALUES (%s, %s, %s, %s, 'open', %s, %s, now()) RETURNING ticket_id, status",
        (farmer_id, domain, reason_rule, language, expert, Jsonb(snapshot)),
    ).fetchone()
    return _result(row[0], row[1], domain, expert, existing=False)


def list_my_tickets(conn) -> list[dict]:
    """The caller's visible tickets (RLS) with any expert replies, newest first."""

    tickets = conn.execute(
        "SELECT ticket_id, domain, reason_rule, language, status, created_at, updated_at, "
        "context_snapshot->>'question' FROM app.tickets ORDER BY ticket_id DESC"
    ).fetchall()
    messages = conn.execute(
        "SELECT ticket_id, author_role, text, language, created_at FROM app.ticket_messages "
        "ORDER BY created_at"
    ).fetchall()
    by_ticket: dict[int, list[dict]] = {}
    for ticket_id, role, text, language, created in messages:
        by_ticket.setdefault(ticket_id, []).append(
            {"author_role": role, "text": text, "language": language, "created_at": created.isoformat()}
        )
    return [
        {
            "ticket_id": ticket_ref(ticket_id),
            "domain": domain,
            "reason_rule": rule,
            "language": language,
            "status": status,
            "question": question,
            "created_at": created.isoformat() if created else None,
            "updated_at": updated.isoformat() if updated else None,
            "messages": by_ticket.get(ticket_id, []),
        }
        for ticket_id, domain, rule, language, status, created, updated, question in tickets
    ]

