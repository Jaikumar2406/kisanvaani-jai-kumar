"""Own-order tools (LLD section 5, M2a). RLS restricts rows to the caller."""

from __future__ import annotations

from datetime import date

from common.models import Fact, Source, ToolResult


def _as_float(value):
    return None if value is None or value == "" else float(value)


OPEN_STATUSES = {"placed", "packed", "dispatched"}


def days_late(order_status: str | None, expected, fixed_today: date | None) -> int | None:
    """Days an undelivered order is past its expected date (30 pack orders are, most with no reason)."""

    if fixed_today is None or not expected or str(order_status or "").lower() not in OPEN_STATUSES:
        return None
    late = (fixed_today - date.fromisoformat(str(expected)[:10])).days
    return late if late > 0 else None


def get_my_orders(conn, *, farmer_id: str, status: str | None = None,
                  fixed_today: date | None = None) -> ToolResult:
    query = (
        "SELECT order_id, depot_id, item_name, qty, unit, amount_rs, status, "
        "ordered_on, expected_delivery, delivered_on, payment_mode, delay_reason "
        "FROM farmer.orders WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if status:
        query += " AND lower(status) = lower(%s)"
        params.append(status)
    query += " ORDER BY ordered_on DESC, order_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no orders with status {status}" if status else "no orders found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [Fact(key="order_count", value=len(rows))]
    latest_ordered: str | None = None
    for (
        order_id, _depot, item, _qty, _unit, amount, order_status, ordered, expected, delivered,
        payment_mode, delay_reason,
    ) in rows:
        facts.append(Fact(key=f"order:{order_id}:status", value=order_status or ""))
        facts.append(Fact(key=f"order:{order_id}:item", value=item or ""))
        number = _as_float(amount)
        if number is not None:
            facts.append(Fact(key=f"order:{order_id}:amount_rs", value=number, unit="Rs"))
        facts.append(Fact(key=f"order:{order_id}:ordered_on", value=str(ordered) if ordered else ""))
        facts.append(Fact(key=f"order:{order_id}:expected_delivery", value=str(expected) if expected else ""))
        facts.append(Fact(key=f"order:{order_id}:delivered_on", value=str(delivered) if delivered else ""))
        if payment_mode:
            facts.append(Fact(key=f"order:{order_id}:payment_mode", value=payment_mode))
        if delay_reason:
            facts.append(Fact(key=f"order:{order_id}:delay_reason", value=delay_reason))
        late = days_late(order_status, expected, fixed_today)
        if late:
            facts.append(Fact(key=f"order:{order_id}:days_late", value=late, unit="days"))
        if ordered and (latest_ordered is None or str(ordered) > latest_ordered):
            latest_ordered = str(ordered)

    source = Source(type="table", name="orders", file="orders.csv", as_of=latest_ordered)
    return ToolResult(facts=facts, sources=[source], status="ok")
