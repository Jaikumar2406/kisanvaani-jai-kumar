"""Supply-chain tools: depots, stock, cold storage and own bookings (M2b)."""

from __future__ import annotations

from typing import Any

from common.models import Fact, Source, ToolResult


def _num(value: Any) -> float | None:
    return None if value is None or value == "" else float(value)


def _clean(value: Any) -> str:
    return str(value or "").strip()


def get_depot(conn, *, district: str) -> ToolResult:
    rows = conn.execute(
        "SELECT depot_id, name, state, district, villages_served, phone, open_hours "
        "FROM ref.depots WHERE lower(district) = lower(%s) ORDER BY depot_id",
        (district,),
    ).fetchall()
    if not rows:
        return ToolResult(status="not_listed", caveats=[f"no depot listed for {district}"])

    facts: list[Fact] = [Fact(key="depot_count", value=len(rows))]
    for depot_id, name, state, item_district, villages, phone, hours in rows:
        facts.append(Fact(key=f"depot:{depot_id}:name", value=_clean(name)))
        facts.append(Fact(key=f"depot:{depot_id}:state", value=_clean(state)))
        facts.append(Fact(key=f"depot:{depot_id}:district", value=_clean(item_district)))
        if villages:
            facts.append(Fact(key=f"depot:{depot_id}:villages_served", value=_clean(villages)))
        if phone:
            facts.append(Fact(key=f"depot:{depot_id}:phone", value=_clean(phone)))
        if hours:
            facts.append(Fact(key=f"depot:{depot_id}:open_hours", value=_clean(hours)))

    source = Source(type="table", name="depots", file="depots.csv")
    return ToolResult(facts=facts, sources=[source], status="ok")


def get_depot_stock(
    conn,
    *,
    item: str,
    district: str | None = None,
    depot_id: str | None = None,
) -> ToolResult:
    query = (
        "SELECT i.depot_id, d.name, d.district, i.item_id, i.item_name, i.unit, "
        "i.qty_available, i.price_rs_per_unit, i.next_restock_date, i.last_updated "
        "FROM ops.depot_inventory i LEFT JOIN ref.depots d ON d.depot_id = i.depot_id "
        "WHERE (lower(i.item_name) LIKE '%%' || lower(%s) || '%%' OR lower(i.item_id) = lower(%s))"
    )
    params: list = [item, item]
    if district:
        query += " AND lower(d.district) = lower(%s)"
        params.append(district)
    if depot_id:
        query += " AND i.depot_id = %s"
        params.append(depot_id)
    query += " ORDER BY i.depot_id, i.item_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        scope = f" in {district}" if district else ""
        return ToolResult(status="not_listed", caveats=[f"no depot stock for {item}{scope}"])

    facts: list[Fact] = [Fact(key="stock_count", value=len(rows))]
    caveats: list[str] = []
    latest = ""
    for item_depot, depot_name, item_district, item_id, item_name, unit, qty, price, restock, updated in rows:
        prefix = f"stock:{item_depot}:{item_id}"
        facts.append(Fact(key=f"{prefix}:depot_name", value=_clean(depot_name)))
        facts.append(Fact(key=f"{prefix}:district", value=_clean(item_district)))
        facts.append(Fact(key=f"{prefix}:item_name", value=_clean(item_name)))
        quantity = _num(qty)
        if quantity is not None:
            facts.append(Fact(key=f"{prefix}:qty_available", value=quantity, unit=_clean(unit) or None, source_ids=[0]))
            if quantity <= 0:
                caveats.append(f"{item_name} is out of stock at {item_depot}")
        cost = _num(price)
        if cost is not None:
            facts.append(Fact(key=f"{prefix}:price_rs_per_unit", value=cost, unit="Rs", source_ids=[0]))
        if restock:
            facts.append(Fact(key=f"{prefix}:next_restock_date", value=str(restock)))
        if updated:
            stamp = str(updated)
            facts.append(Fact(key=f"{prefix}:last_updated", value=stamp))
            latest = max(latest, stamp)

    source = Source(type="table", name="depot_inventory", file="depot_inventory.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")


def get_cold_storage(conn, *, crop: str | None, district: str) -> ToolResult:
    # The place may be a district (Nashik) or a facility location (Lasalgaon).
    rows = conn.execute(
        "SELECT facility_id, name, location, capacity_quintal, free_quintal, "
        "rate_rs_per_quintal_per_month, suitable_for, min_booking_quintal, last_updated "
        "FROM ops.cold_storage WHERE lower(suitable_for) LIKE '%%' || lower(%s) || '%%' "
        "AND (lower(district) = lower(%s) OR lower(location) = lower(%s)) ORDER BY facility_id",
        (crop or "", district, district),
    ).fetchall()
    if not rows:
        what = f" for {crop}" if crop else ""
        return ToolResult(status="not_listed", caveats=[f"no cold storage{what} in {district}"])

    facts: list[Fact] = [Fact(key="facility_count", value=len(rows))]
    caveats: list[str] = []
    latest = ""
    for facility_id, name, location, capacity, free, rate, suitable, min_booking, updated in rows:
        prefix = f"facility:{facility_id}"
        facts.append(Fact(key=f"{prefix}:name", value=_clean(name)))
        facts.append(Fact(key=f"{prefix}:location", value=_clean(location)))
        facts.append(Fact(key=f"{prefix}:suitable_for", value=_clean(suitable)))
        capacity_number = _num(capacity)
        if capacity_number is not None:
            facts.append(Fact(key=f"{prefix}:capacity_quintal", value=capacity_number, unit="quintal", source_ids=[0]))
        free_number = _num(free)
        if free_number is not None:
            facts.append(Fact(key=f"{prefix}:free_quintal", value=free_number, unit="quintal", source_ids=[0]))
            if free_number <= 0:
                caveats.append(f"{name} has no free capacity")
        rate_number = _num(rate)
        if rate_number is not None:
            facts.append(
                Fact(
                    key=f"{prefix}:rate_rs_per_quintal_per_month",
                    value=rate_number,
                    unit="Rs/quintal/month",
                    source_ids=[0],
                )
            )
        minimum = _num(min_booking)
        if minimum is not None:
            facts.append(Fact(key=f"{prefix}:min_booking_quintal", value=minimum, unit="quintal", source_ids=[0]))
        if updated:
            stamp = str(updated)
            facts.append(Fact(key=f"{prefix}:last_updated", value=stamp))
            latest = max(latest, stamp)

    source = Source(type="table", name="cold_storage", file="cold_storage.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], caveats=caveats, status="ok")


def get_my_bookings(conn, *, farmer_id: str, status: str | None = None) -> ToolResult:
    query = (
        "SELECT booking_id, facility_id, commodity, quantity_quintal, from_date, to_date, "
        "status, amount_due_rs FROM farmer.storage_bookings WHERE farmer_id = %s"
    )
    params: list = [farmer_id]
    if status:
        query += " AND lower(status) = lower(%s)"
        params.append(status)
    query += " ORDER BY from_date DESC, booking_id"

    rows = conn.execute(query, tuple(params)).fetchall()
    if not rows:
        note = f"no bookings with status {status}" if status else "no bookings found"
        return ToolResult(status="empty", caveats=[note])

    facts: list[Fact] = [Fact(key="booking_count", value=len(rows))]
    latest = ""
    for booking_id, facility_id, commodity, quantity, from_date, to_date, booking_status, due in rows:
        prefix = f"booking:{booking_id}"
        facts.append(Fact(key=f"{prefix}:facility_id", value=_clean(facility_id)))
        facts.append(Fact(key=f"{prefix}:commodity", value=_clean(commodity)))
        quantity_number = _num(quantity)
        if quantity_number is not None:
            facts.append(Fact(key=f"{prefix}:quantity_quintal", value=quantity_number, unit="quintal", source_ids=[0]))
        facts.append(Fact(key=f"{prefix}:from_date", value=str(from_date) if from_date else ""))
        facts.append(Fact(key=f"{prefix}:to_date", value=str(to_date) if to_date else ""))
        facts.append(Fact(key=f"{prefix}:status", value=_clean(booking_status)))
        due_number = _num(due)
        if due_number is not None:
            facts.append(Fact(key=f"{prefix}:amount_due_rs", value=due_number, unit="Rs", source_ids=[0]))
        if from_date:
            latest = max(latest, str(from_date))

    source = Source(type="table", name="storage_bookings", file="storage_bookings.csv", as_of=latest or None)
    return ToolResult(facts=facts, sources=[source], status="ok")
