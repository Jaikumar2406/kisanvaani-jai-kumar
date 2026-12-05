"""Own finance tools for farmers: loans, ledger, claims and subsidies (M2b)."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from common.models import Fact, Source, ToolResult


def _num(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)


def _clean(value: Any) -> str:
    return str(value or "").strip()


def _optional(fact_key: str, value: Any, unit: str | None = None) -> Fact | None:
    text = _clean(value)
    if not text:
        return None
    return Fact(key=fact_key, value=text, unit=unit)


def get_my_loans(conn, *, farmer_id: str, status: str | None = None) -> ToolResult:
    query = (
        "SELECT loan_id, type, sanctioned_limit_rs, outstanding_rs, interest_rate_pct, "
        "prompt_repayment_rate_pct, next_due_date, next_due_amount_rs, status, days_overdue, lender "
        "FROM farmer.loans WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if status:
        query += " AND lower(status) = lower(%s)"
        params.append(status)
    query += " ORDER BY next_due_date, loan_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no loans with status {status}" if status else "no loans found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [Fact(key="loan_count", value=len(rows))]
    latest = ""
    for loan_id, loan_type, limit, outstanding, interest, prompt, due_date, due_amount, loan_status, overdue, lender in rows:
        prefix = f"loan:{loan_id}"
        facts.append(Fact(key=f"{prefix}:type", value=_clean(loan_type)))
        facts.append(Fact(key=f"{prefix}:status", value=_clean(loan_status)))
        for key, value in (
            ("sanctioned_limit_rs", limit),
            ("outstanding_rs", outstanding),
            ("interest_rate_pct", interest),
            ("prompt_repayment_rate_pct", prompt),
            ("next_due_amount_rs", due_amount),
        ):
            number = _num(value)
            if number is not None:
                unit = "%" if key.endswith("_pct") else "Rs"
                facts.append(Fact(key=f"{prefix}:{key}", value=number, unit=unit, source_ids=[0]))
        if due_date:
            facts.append(Fact(key=f"{prefix}:next_due_date", value=str(due_date)))
            latest = max(latest, str(due_date))
        if overdue is not None:
            facts.append(Fact(key=f"{prefix}:days_overdue", value=int(overdue), unit="days", source_ids=[0]))
        for key, value in (("lender", lender),):
            fact = _optional(f"{prefix}:{key}", value)
            if fact:
                facts.append(fact)

    source = Source(type="table", name="loans", file="loans.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], status="ok")


def get_my_ledger(
    conn,
    *,
    farmer_id: str,
    days: int | None = None,
    fixed_today: date,
) -> ToolResult:
    query = (
        "SELECT txn_id, date, type, amount_rs, description, reference, member_account_balance_rs "
        "FROM farmer.ledger WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if days:
        query += " AND date > %s"
        params.append(fixed_today - timedelta(days=days))
    query += " ORDER BY date DESC, txn_id DESC"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no ledger entries in the last {days} days" if days else "no ledger entries found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [
        Fact(key="txn_count", value=len(rows)),
        Fact(key="member_account_balance_rs", value=_num(rows[0][6]) or 0.0, unit="Rs", source_ids=[0]),
    ]
    latest = ""
    for txn_id, txn_date, txn_type, amount, description, reference, balance in rows:
        prefix = f"txn:{txn_id}"
        facts.append(Fact(key=f"{prefix}:date", value=str(txn_date) if txn_date else ""))
        facts.append(Fact(key=f"{prefix}:type", value=_clean(txn_type)))
        amount_number = _num(amount)
        if amount_number is not None:
            facts.append(Fact(key=f"{prefix}:amount_rs", value=amount_number, unit="Rs", source_ids=[0]))
        for key, value in (("description", description), ("reference", reference)):
            fact = _optional(f"{prefix}:{key}", value)
            if fact:
                facts.append(fact)
        balance_number = _num(balance)
        if balance_number is not None:
            facts.append(Fact(key=f"{prefix}:member_account_balance_rs", value=balance_number, unit="Rs", source_ids=[0]))
        if txn_date:
            latest = max(latest, str(txn_date))

    source = Source(type="table", name="ledger", file="ledger.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], status="ok")


def get_my_claims(conn, *, farmer_id: str, status: str | None = None) -> ToolResult:
    query = (
        "SELECT claim_id, scheme, crop, season, sum_insured_rs, loss_reported_on, cause, status, "
        "assessed_loss_pct, approved_amount_rs, paid_on, rejection_reason "
        "FROM farmer.insurance_claims WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if status:
        query += " AND lower(status) = lower(%s)"
        params.append(status)
    query += " ORDER BY loss_reported_on DESC, claim_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no claims with status {status}" if status else "no insurance claims found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [Fact(key="claim_count", value=len(rows))]
    latest = ""
    for claim_id, scheme, crop, season, insured, reported, cause, claim_status, assessed, approved, paid, rejection in rows:
        prefix = f"claim:{claim_id}"
        facts.append(Fact(key=f"{prefix}:scheme", value=_clean(scheme)))
        facts.append(Fact(key=f"{prefix}:crop", value=_clean(crop)))
        facts.append(Fact(key=f"{prefix}:season", value=_clean(season)))
        facts.append(Fact(key=f"{prefix}:status", value=_clean(claim_status)))
        for key, value in (("sum_insured_rs", insured), ("assessed_loss_pct", assessed), ("approved_amount_rs", approved)):
            number = _num(value)
            if number is not None:
                unit = "%" if key.endswith("_pct") else "Rs"
                facts.append(Fact(key=f"{prefix}:{key}", value=number, unit=unit, source_ids=[0]))
        if reported:
            facts.append(Fact(key=f"{prefix}:loss_reported_on", value=str(reported)))
            latest = max(latest, str(reported))
        if paid:
            facts.append(Fact(key=f"{prefix}:paid_on", value=str(paid)))
            latest = max(latest, str(paid))
        for key, value in (("cause", cause), ("rejection_reason", rejection)):
            fact = _optional(f"{prefix}:{key}", value)
            if fact:
                facts.append(fact)

    source = Source(type="table", name="insurance_claims", file="insurance_claims.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], status="ok")


def get_my_subsidies(conn, *, farmer_id: str, status: str | None = None) -> ToolResult:
    query = (
        "SELECT application_id, scheme_id, applied_on, area_acres, status, subsidy_rs, paid_on, note "
        "FROM farmer.subsidy_applications WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if status:
        query += " AND lower(status) = lower(%s)"
        params.append(status)
    query += " ORDER BY applied_on DESC, application_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no subsidy applications with status {status}" if status else "no subsidy applications found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [Fact(key="application_count", value=len(rows))]
    latest = ""
    for application_id, scheme_id, applied, area, app_status, subsidy, paid, note in rows:
        prefix = f"application:{application_id}"
        facts.append(Fact(key=f"{prefix}:scheme_id", value=_clean(scheme_id)))
        facts.append(Fact(key=f"{prefix}:status", value=_clean(app_status)))
        area_number = _num(area)
        if area_number is not None:
            facts.append(Fact(key=f"{prefix}:area_acres", value=area_number, unit="acres", source_ids=[0]))
        subsidy_number = _num(subsidy)
        if subsidy_number is not None:
            facts.append(Fact(key=f"{prefix}:subsidy_rs", value=subsidy_number, unit="Rs", source_ids=[0]))
        if applied:
            facts.append(Fact(key=f"{prefix}:applied_on", value=str(applied)))
            latest = max(latest, str(applied))
        if paid:
            facts.append(Fact(key=f"{prefix}:paid_on", value=str(paid)))
            latest = max(latest, str(paid))
        fact = _optional(f"{prefix}:note", note)
        if fact:
            facts.append(fact)

    source = Source(type="table", name="subsidy_applications", file="subsidy_applications.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], status="ok")
