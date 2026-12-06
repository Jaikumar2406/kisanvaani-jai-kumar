"""Verdict helpers. Every verdict names its rule and, if it speaks, its message key."""

from __future__ import annotations

from common.models import Verdict

from .messages import render


def passed() -> Verdict:
    return Verdict(verdict="PASS")


def block(rule_id: str, action: str, message_key: str, language: str, *, also_escalate: bool = False,
          domain: str | None = None, **values) -> Verdict:
    details = {"message": render(message_key, language, **values), "also_escalate": also_escalate}
    if domain:
        details["domain"] = domain
    if also_escalate:
        details["ticket_line"] = render("ticket_created", language, ticket_id="{ticket_id}")
    return Verdict(verdict="BLOCK", rule_id=rule_id, action=action, message_key=message_key, details=details)


def escalate(rule_id: str, message_key: str, language: str, domain: str, **values) -> Verdict:
    details = {
        "message": render(message_key, language, **values),
        "domain": domain,
        "ticket_line": render("ticket_created", language, ticket_id="{ticket_id}"),
    }
    return Verdict(verdict="ESCALATE", rule_id=rule_id, message_key=message_key, details=details)


def rewrite(rule_ids: list[str], text: str, notes: list[str], language: str, domain: str) -> Verdict:
    """A corrected draft. If it still fails, the orchestrator escalates with ``escalation``."""

    return Verdict(
        verdict="REWRITE",
        rule_id=rule_ids[0],
        details={
            "rewritten": text,
            "rules": rule_ids,
            "notes": notes,
            "escalation": {
                "message": render("escalated_next_steps", language),
                "ticket_line": render("ticket_created", language, ticket_id="{ticket_id}"),
                "domain": domain,
            },
        },
    )
