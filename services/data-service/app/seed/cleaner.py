"""Deterministic data cleaner for the seed job (P05).

Every rule returns findings instead of raising, so one bad row never stops the
load. The loader writes findings to app.data_quality_issues, moves rejected
rows to app.quarantined_rows, and inserts only the rows that pass.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Callable

# Rows with these dates after the fixed date are impossible events.
FUTURE_EVENT_DATES: dict[str, tuple[str, ...]] = {
    "farmer.orders": ("ordered_on", "delivered_on"),
    "farmer.ledger": ("date",),
    "farmer.insurance_claims": ("loss_reported_on", "paid_on"),
    "farmer.subsidy_applications": ("applied_on", "paid_on"),
}

# The schema says negative prices and quantities are bad. Money movements in the
# ledger may legitimately be negative (debit/credit), so they are not listed.
NONNEGATIVE_FIELDS = {
    "min_price", "max_price", "modal_price", "arrivals_tonnes",
    "msp_rs_per_quintal", "coop_procurement_rate_rs_per_quintal",
    "price_rs_per_unit", "rate_rs_per_quintal_per_month",
    "qty", "qty_available", "quantity_quintal", "capacity_quintal",
    "free_quintal", "min_booking_quintal", "land_acres", "area_acres",
    "max_dose_per_acre", "water_litres_per_acre", "max_sprays_per_season",
    "pre_harvest_interval_days", "do_not_spray_if_rain_within_hours",
    "sanctioned_limit_rs", "outstanding_rs", "interest_rate_pct",
    "prompt_repayment_rate_pct", "next_due_amount_rs", "days_overdue",
    "sum_insured_rs", "assessed_loss_pct", "approved_amount_rs", "subsidy_rs",
    "amount_due_rs",
}

UNIT_FIELDS: dict[str, tuple[str, set[str], dict[str, str]]] = {
    "market.mandi_prices": (
        "unit",
        {"rs/quintal"},
        {"₹/quintal": "Rs/quintal", "rs per quintal": "Rs/quintal", "quintal": "Rs/quintal"},
    ),
    "ops.depot_inventory": (
        "unit",
        {"bag", "bottle", "kg", "kit", "pack", "packet", "piece"},
        {},
    ),
    "farmer.orders": (
        "unit",
        {"bag", "bottle", "kg", "kit", "pack", "packet", "piece"},
        {},
    ),
    "ref.dose_limits": (
        "dose_unit",
        {"g", "ml", "l", "kg"},
        {"gram": "g", "grams": "g", "litre": "l", "liter": "l", "litres": "l"},
    ),
}

# Text fields where repeated or edge whitespace is safe to normalise. Names are
# collapsed, never re-cased, because the pack mixes English and Indic scripts.
NORMALISE_TEXT_FIELDS = {
    "name", "district", "state", "village", "mandi", "commodity", "item_name",
    "data_set_note", "dataset_note", "location", "suitable_for", "villages",
    "villages_served", "crops", "domains", "languages", "open_hours",
}

TEXT_KINDS = {"text"}
DATE_KINDS = {"date"}
TS_KINDS = {"ts"}


@dataclass
class QualityIssue:
    table_name: str
    row_ref: str
    issue_type: str
    detail: str
    action: str  # kept | fixed | quarantined | flagged


@dataclass
class Quarantine:
    source: str
    row_ref: str
    raw: dict[str, Any]
    reason: str


@dataclass
class CleanResult:
    rows: list[dict]
    issues: list[QualityIssue] = field(default_factory=list)
    quarantined: list[Quarantine] = field(default_factory=list)
    read_count: int = 0

    @property
    def kept_count(self) -> int:
        return len(self.rows)


def _row_ref(key: tuple[str, ...], row: dict, fallback: str) -> str:
    if key:
        return "/".join(str(row.get(name) or "") for name in key)
    for name in fallback.split(","):
        value = str(row.get(name.strip()) or "").strip()
        if value:
            return value
    return "-"


def _normalise_row(row: dict, fields: set[str], ref: str) -> tuple[dict, list[QualityIssue]]:
    cleaned = dict(row)
    issues: list[QualityIssue] = []
    for name in list(cleaned):
        value = cleaned[name]
        if value is None:
            cleaned[name] = ""
            continue
        text = str(value)
        if name in fields:
            text = " ".join(text.split())
        else:
            text = text.strip()
        if text != str(value):
            issues.append(QualityIssue("-", ref, "whitespace", f"{name} normalised", "fixed"))
        cleaned[name] = text
    return cleaned, issues


def _parse_date(value: Any, *, ts: bool = False):
    text = str(value or "").strip()
    if not text:
        return None
    try:
        if ts:
            return datetime.fromisoformat(text.replace("Z", "+00:00"))
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    text = str(value or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _dedupe(rows: list[dict], key: tuple[str, ...], table: str) -> tuple[list[dict], list[QualityIssue]]:
    """Keep the last row for a duplicate key, matching "keep latest"."""
    if not key:
        seen: dict[tuple, int] = {}
        for row in rows:
            seen[tuple(sorted(row.items()))] = 0
        if len(seen) == len(rows):
            return rows, []
        unique: list[dict] = []
        seen_rows: set[tuple] = set()
        issues: list[QualityIssue] = []
        for row in rows:
            marker = tuple(sorted(row.items()))
            if marker in seen_rows:
                issues.append(
                    QualityIssue(table, "-", "duplicate_row", "exact duplicate row dropped", "fixed")
                )
                continue
            seen_rows.add(marker)
            unique.append(row)
        return unique, issues

    by_key: dict[tuple, dict] = {}
    duplicates = 0
    for row in rows:
        marker = tuple(str(row.get(name) or "").strip() for name in key)
        if marker in by_key:
            duplicates += 1
        by_key[marker] = row
    if not duplicates:
        return rows, []
    issue = QualityIssue(
        table,
        "-",
        "duplicate_key",
        f"{duplicates} duplicate key row(s) dropped; kept the last",
        "fixed",
    )
    return list(by_key.values()), [issue]


def clean_rows(
    *,
    table: str,
    columns: dict[str, str],
    key: tuple[str, ...],
    rows: list[dict],
    fixed_today: date,
    orphan_check: Callable[[str, str], bool] | None = None,
    fallback_ref: str = "",
) -> CleanResult:
    """Apply every cleaner rule to one table's raw CSV rows."""
    result = CleanResult(rows=[], read_count=len(rows))

    deduped, duplicate_issues = _dedupe(rows, key, table)
    result.issues.extend(duplicate_issues)

    unit_field, allowed_units, unit_aliases = UNIT_FIELDS.get(table, ("", set(), {}))
    future_fields = set(FUTURE_EVENT_DATES.get(table, ()))

    for raw in deduped:
        ref = _row_ref(key, raw, fallback_ref)
        row, whitespace_issues = _normalise_row(raw, NORMALISE_TEXT_FIELDS, ref)
        result.issues.extend(whitespace_issues)
        rejection: str | None = None

        for name, kind in columns.items():
            value = row.get(name, "")
            if not str(value).strip():
                continue
            if kind in DATE_KINDS and _parse_date(value) is None:
                rejection = f"{name} is not a valid date: {value}"
                break
            if kind in TS_KINDS and _parse_date(value, ts=True) is None:
                rejection = f"{name} is not a valid timestamp: {value}"
                break
            if kind in {"num", "int"}:
                number = _number(value)
                if number is None:
                    rejection = f"{name} is not numeric: {value}"
                    break
                if kind == "int" and number != int(number):
                    rejection = f"{name} is not an integer: {value}"
                    break
                if name in NONNEGATIVE_FIELDS and number < 0:
                    rejection = f"{name} is negative: {value}"
                    break

        if rejection is None and future_fields:
            for name in future_fields:
                parsed = _parse_date(row.get(name))
                if parsed is not None and parsed > fixed_today:
                    rejection = f"{name} {parsed.isoformat()} is after {fixed_today.isoformat()}"
                    break

        if rejection is None and row.get("min_price") and row.get("max_price"):
            low, high = _number(row["min_price"]), _number(row["max_price"])
            if low is not None and high is not None and low > high:
                rejection = f"min_price {low:g} is greater than max_price {high:g}"

        if rejection is None and unit_field and row.get(unit_field):
            original = str(row[unit_field])
            unit = unit_aliases.get(original.strip().lower(), original.strip())
            if unit.lower() not in allowed_units:
                rejection = f"{unit_field} {original!r} is not one of {sorted(allowed_units)}"
            elif unit != original:
                row[unit_field] = unit
                result.issues.append(
                    QualityIssue(table, ref, "unit_normalised", f"{original} -> {unit}", "fixed")
                )

        if rejection is None and orphan_check:
            for name, parent_table in ORPHAN_PARENTS.get(table, []):
                value = str(row.get(name) or "").strip()
                if value and orphan_check(name, value):
                    rejection = f"{name} {value} does not exist in {parent_table}"
                    break

        if rejection:
            result.issues.append(
                QualityIssue(table, ref, "quarantined_row", rejection, "quarantined")
            )
            result.quarantined.append(Quarantine(table, ref, row, rejection))
        else:
            result.rows.append(row)

    result.issues = [
        QualityIssue(
            table_name=table if issue.table_name == "-" else issue.table_name,
            row_ref=issue.row_ref,
            issue_type=issue.issue_type,
            detail=issue.detail,
            action=issue.action,
        )
        for issue in result.issues
    ]
    return result


def staff_alignment_issues(
    staff: dict[str, str],
    farmers: list[tuple[str, str, str]],
) -> list[QualityIssue]:
    """Flag a field_officer_id that is missing or covers another district (D-14)."""
    issues: list[QualityIssue] = []
    for farmer_id, officer_id, district in farmers:
        officer_district = staff.get(officer_id)
        if officer_district is None:
            detail = f"field_officer_id {officer_id} is not in app.staff"
        elif officer_district != str(district or "").strip().lower():
            detail = f"field_officer_id {officer_id} covers {officer_district}, farmer is in {district}"
        else:
            continue
        issues.append(QualityIssue("farmer.farmers", farmer_id, "officer_mismatch", detail, "flagged"))
    return issues


ORPHAN_PARENTS: dict[str, list[tuple[str, str]]] = {
    "farmer.orders": [("farmer_id", "farmer.farmers"), ("depot_id", "ref.depots")],
    "farmer.storage_bookings": [("farmer_id", "farmer.farmers"), ("facility_id", "ops.cold_storage")],
    "farmer.loans": [("farmer_id", "farmer.farmers")],
    "farmer.ledger": [("farmer_id", "farmer.farmers")],
    "farmer.insurance_claims": [("farmer_id", "farmer.farmers")],
    "farmer.subsidy_applications": [
        ("farmer_id", "farmer.farmers"), ("scheme_id", "ref.schemes"),
    ],
    "ops.depot_inventory": [("depot_id", "ref.depots")],
}
