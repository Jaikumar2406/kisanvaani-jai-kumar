"""Tool registry: validates args and dispatches to the typed tools."""

from __future__ import annotations

from datetime import date as DateValue

from pydantic import BaseModel, Field

from common.models import Identity, ToolResult

from ..config import Settings
from . import finance, market, orders, reference, supply, tickets, weather

TOOL_NAMES = [
    "get_latest_price",
    "get_price_history",
    "get_msp",
    "get_weather",
    "get_chemical",
    "get_dose_limit",
    "glossary_lookup",
    "get_depot",
    "get_depot_stock",
    "get_cold_storage",
    "get_schemes",
    "get_my_orders",
    "get_my_bookings",
    "get_my_loans",
    "get_my_ledger",
    "get_my_claims",
    "get_farmer_loans",
    "create_ticket",
    "get_my_subsidies",
]


class LatestPriceArgs(BaseModel):
    commodity: str = Field(min_length=1)
    district: str = Field(min_length=1)


class PriceHistoryArgs(BaseModel):
    commodity: str = Field(min_length=1)
    district: str = Field(min_length=1)
    days: int = Field(default=30, gt=0, le=365)


class MspArgs(BaseModel):
    commodity: str = Field(min_length=1)
    season: str | None = None


class WeatherArgs(BaseModel):
    district: str = Field(min_length=1)
    date: DateValue | None = None


class ChemicalArgs(BaseModel):
    name: str = Field(min_length=1)


class DoseLimitArgs(BaseModel):
    chemical: str = Field(min_length=1)
    crop: str = Field(min_length=1)
    target: str | None = None


class GlossaryArgs(BaseModel):
    term: str = Field(min_length=1)
    language: str | None = None


class DepotArgs(BaseModel):
    district: str = Field(min_length=1)


class DepotStockArgs(BaseModel):
    item: str = Field(min_length=1)
    district: str | None = None
    depot_id: str | None = None


class ColdStorageArgs(BaseModel):
    crop: str | None = None
    district: str = Field(min_length=1)


class MyOrdersArgs(BaseModel):
    status: str | None = None


class MyBookingsArgs(BaseModel):
    status: str | None = None


class MyLoansArgs(BaseModel):
    status: str | None = None


class MyLedgerArgs(BaseModel):
    days: int | None = Field(default=None, gt=0, le=3650)


class MyClaimsArgs(BaseModel):
    status: str | None = None


class MySubsidiesArgs(BaseModel):
    status: str | None = None


class FarmerLoansArgs(BaseModel):
    farmer_id: str = Field(pattern=r"^F\d{4}$")


class CreateTicketArgs(BaseModel):
    domain: str = Field(pattern=r"^(crop_health|inputs|finance|schemes|supply_chain|market)$")
    reason_rule: str = Field(min_length=1, max_length=16)
    language: str | None = None
    question: str = Field(min_length=1, max_length=2000)
    context: dict = Field(default_factory=dict)


# Tools limited to one role. get_my_* stays farmer-only in main.py; RLS still
# limits a field officer to farmers in their own district.
TOOL_ROLES = {
    "get_farmer_loans": {"field_officer"},
    "create_ticket": {"farmer"},
}


def run_tool(tool: str, conn, identity: Identity, args: dict, settings: Settings) -> ToolResult:
    if tool == "get_latest_price":
        parsed = LatestPriceArgs(**args)
        return market.get_latest_price(
            conn,
            commodity=parsed.commodity,
            district=parsed.district,
            feeds_dir=settings.feeds_dir,
            fixed_today=settings.fixed_today,
            stale_days=settings.price_stale_days,
        )
    if tool == "get_price_history":
        parsed = PriceHistoryArgs(**args)
        return market.get_price_history(
            conn,
            commodity=parsed.commodity,
            district=parsed.district,
            days=parsed.days,
            fixed_today=settings.fixed_today,
        )
    if tool == "get_msp":
        parsed = MspArgs(**args)
        return reference.get_msp(conn, commodity=parsed.commodity, season=parsed.season)
    if tool == "get_weather":
        parsed = WeatherArgs(**args)
        return weather.get_weather(
            feeds_dir=settings.feeds_dir,
            district=parsed.district,
            day=parsed.date,
            fixed_today=settings.fixed_today,
        )
    if tool == "get_chemical":
        parsed = ChemicalArgs(**args)
        return reference.get_chemical(conn, name=parsed.name)
    if tool == "get_dose_limit":
        parsed = DoseLimitArgs(**args)
        return reference.get_dose_limit(
            conn,
            chemical=parsed.chemical,
            crop=parsed.crop,
            target=parsed.target,
        )
    if tool == "glossary_lookup":
        parsed = GlossaryArgs(**args)
        return reference.glossary_lookup(conn, term=parsed.term, language=parsed.language)
    if tool == "get_depot":
        parsed = DepotArgs(**args)
        return supply.get_depot(conn, district=parsed.district)
    if tool == "get_depot_stock":
        parsed = DepotStockArgs(**args)
        return supply.get_depot_stock(
            conn,
            item=parsed.item,
            district=parsed.district,
            depot_id=parsed.depot_id,
        )
    if tool == "get_cold_storage":
        parsed = ColdStorageArgs(**args)
        return supply.get_cold_storage(conn, crop=parsed.crop, district=parsed.district)
    if tool == "get_schemes":
        return reference.get_schemes(conn)
    if tool == "get_my_orders":
        parsed = MyOrdersArgs(**args)
        return orders.get_my_orders(conn, farmer_id=identity.user_id, status=parsed.status,
                                    fixed_today=settings.fixed_today)
    if tool == "get_my_bookings":
        parsed = MyBookingsArgs(**args)
        return supply.get_my_bookings(conn, farmer_id=identity.user_id, status=parsed.status)
    if tool == "get_my_loans":
        parsed = MyLoansArgs(**args)
        return finance.get_my_loans(conn, farmer_id=identity.user_id, status=parsed.status)
    if tool == "get_my_ledger":
        parsed = MyLedgerArgs(**args)
        return finance.get_my_ledger(
            conn,
            farmer_id=identity.user_id,
            days=parsed.days,
            fixed_today=settings.fixed_today,
        )
    if tool == "get_my_claims":
        parsed = MyClaimsArgs(**args)
        return finance.get_my_claims(conn, farmer_id=identity.user_id, status=parsed.status)
    if tool == "get_my_subsidies":
        parsed = MySubsidiesArgs(**args)
        return finance.get_my_subsidies(conn, farmer_id=identity.user_id, status=parsed.status)
    if tool == "get_farmer_loans":
        parsed = FarmerLoansArgs(**args)
        return finance.get_my_loans(conn, farmer_id=parsed.farmer_id)
    if tool == "create_ticket":
        parsed = CreateTicketArgs(**args)
        return tickets.create_ticket(
            conn,
            farmer_id=identity.user_id,
            domain=parsed.domain,
            reason_rule=parsed.reason_rule,
            language=parsed.language,
            question=parsed.question,
            context=parsed.context,
        )

    raise KeyError(tool)
