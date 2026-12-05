"""Tool registry: validates args and dispatches to the typed tools."""

from __future__ import annotations

from pydantic import BaseModel, Field

from common.models import Identity, ToolResult

from ..config import Settings
from . import market, orders

TOOL_NAMES = ["get_latest_price", "get_price_history", "get_my_orders"]


class LatestPriceArgs(BaseModel):
    commodity: str = Field(min_length=1)
    district: str = Field(min_length=1)


class PriceHistoryArgs(BaseModel):
    commodity: str = Field(min_length=1)
    district: str = Field(min_length=1)
    days: int = Field(default=30, gt=0, le=365)


class MyOrdersArgs(BaseModel):
    status: str | None = None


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
    if tool == "get_my_orders":
        parsed = MyOrdersArgs(**args)
        return orders.get_my_orders(conn, farmer_id=identity.user_id, status=parsed.status)

    raise KeyError(tool)
