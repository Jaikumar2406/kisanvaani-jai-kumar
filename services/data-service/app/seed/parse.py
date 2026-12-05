"""Tiny, testable value converters used by the seed loader."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal


def clean(value: object) -> str | None:
    """Strip a CSV cell; return None for empty or whitespace-only values."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def to_date(value: object) -> date | None:
    """Parse an ISO date; accept a datetime string by taking its date part."""
    text = clean(value)
    if text is None:
        return None
    return date.fromisoformat(text[:10])


def to_timestamp(value: object) -> datetime | None:
    """Parse an ISO datetime such as 2026-12-01T18:00:00+05:30."""
    text = clean(value)
    if text is None:
        return None
    return datetime.fromisoformat(text)


def to_num(value: object) -> Decimal | None:
    text = clean(value)
    if text is None:
        return None
    return Decimal(text)


def to_int(value: object) -> int | None:
    text = clean(value)
    if text is None:
        return None
    return int(Decimal(text))


def convert(value: object, kind: str):
    """Dispatch on a column kind: text, date, ts, num or int."""
    if kind == "date":
        return to_date(value)
    if kind == "ts":
        return to_timestamp(value)
    if kind == "num":
        return to_num(value)
    if kind == "int":
        return to_int(value)
    return clean(value)
