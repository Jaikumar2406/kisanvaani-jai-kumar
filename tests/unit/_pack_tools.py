"""Test harness for the M6 agents: the orchestrator package plus a pack-backed fake.

``PackTools`` answers the same tool calls as data-service, but reads the raw pack
files (CSV and feed JSON) into memory. It is the oracle from VALIDATION_PLAN:
a bug in data-service cannot hide inside these tests, and a test can change its
in-memory copy of the data (mutation tests) without touching the pack.
"""

from __future__ import annotations

import copy
import csv
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "orchestrator" / "app"
SAFETY_DIR = ROOT / "services" / "safety-service" / "app"
TODAY = date(2026, 12, 1)


def _load_package(name: str, app_dir: Path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, app_dir / "__init__.py", submodule_search_locations=[str(app_dir)]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def load_orchestrator():
    """Import the orchestrator as ``kv_orchestrator`` (gateway already owns ``app``)."""

    return _load_package("kv_orchestrator", APP_DIR)


def load_safety():
    """Import safety-service as ``kv_safety``."""

    return _load_package("kv_safety", SAFETY_DIR)


load_orchestrator()
load_safety()

from common.models import Fact, Source, ToolResult  # noqa: E402


def _csv(name: str) -> list[dict]:
    with open(ROOT / "structured" / name, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _num(value):
    if value in (None, ""):
        return None
    number = float(value)
    return int(number) if number.is_integer() else number


_PACK: dict = {}


def _pack() -> dict:
    if not _PACK:
        for name in (
            "mandi_prices", "msp_procurement", "chemicals", "dose_limits", "glossary",
            "cold_storage", "depots", "depot_inventory", "orders", "loans", "ledger",
            "insurance_claims", "subsidy_applications", "staff", "farmers",
        ):
            _PACK[name] = _csv(f"{name}.csv")
        _PACK["prices_latest"] = json.loads((ROOT / "feeds" / "prices_latest.json").read_text(encoding="utf-8"))
        _PACK["weather"] = {
            path.stem: json.loads(path.read_text(encoding="utf-8"))
            for path in (ROOT / "feeds" / "weather").glob("*.json")
        }
    return _PACK


def _table(name: str, file: str | None = None) -> Source:
    return Source(type="table", name=name, file=file or f"{name}.csv")


class PackTools:
    """Fake ``ToolClient`` over a private copy of the pack."""

    def __init__(self, farmer_id: str | None = None, role: str = "farmer", district: str | None = None):
        self.data = copy.deepcopy(_pack())
        self.farmer_id = farmer_id
        self.role = role
        self.district = district
        self.calls: list[tuple[str, dict]] = []
        self.tickets: list[dict] = []

    def call(self, tool: str, args: dict) -> ToolResult:
        self.calls.append((tool, dict(args)))
        handler = getattr(self, tool, None)
        if handler is None:
            return ToolResult(status="error", caveats=[f"fake has no {tool}"])
        return handler(**{key: value for key, value in args.items() if value is not None})

    def tools_called(self) -> list[str]:
        return [name for name, _ in self.calls]

    # --- market -------------------------------------------------------------
    def get_latest_price(self, commodity: str, district: str) -> ToolResult:
        records = self.data["prices_latest"]["records"]
        record = next(
            (r for r in records if r["commodity"] == commodity.lower() and r["mandi"].lower() == district.lower()),
            None,
        )
        source = Source(type="feed", name="prices_latest.json", file="prices_latest.json")
        if record is None:
            rows = [
                r for r in self.data["mandi_prices"]
                if r["commodity"] == commodity.lower() and district.lower() in (r["district"].lower(), r["mandi"].lower())
            ]
            if not rows:
                return ToolResult(status="not_listed", caveats=[f"no price for {commodity} in {district}"])
            record = sorted(rows, key=lambda r: (r["date"], [-ord(c) for c in r["mandi"]]))[-1]
            source = _table("mandi_prices")
        facts = [
            Fact(key="commodity", value=record["commodity"]),
            Fact(key="mandi", value=record["mandi"]),
            Fact(key="district", value=district),
            Fact(key="date", value=record["date"]),
        ]
        for label in ("modal_price", "min_price", "max_price"):
            facts.append(Fact(key=label, value=_num(record[label]), unit="Rs/quintal", source_ids=[0]))
        caveats = []
        if date.fromisoformat(record["date"]) < TODAY - timedelta(days=2) or record.get("stale_test"):
            caveats.append(f"price data is stale (as of {record['date']})")
        return ToolResult(facts=facts, sources=[source], caveats=caveats)

    def get_price_history(self, commodity: str, district: str, days: int = 30) -> ToolResult:
        since = (TODAY - timedelta(days=days)).isoformat()
        rows = sorted(
            (
                r for r in self.data["mandi_prices"]
                if r["commodity"] == commodity.lower()
                and district.lower() in (r["district"].lower(), r["mandi"].lower())
                and since < r["date"] <= TODAY.isoformat()
            ),
            key=lambda r: r["date"],
        )
        if not rows:
            return ToolResult(status="empty", caveats=[f"no price history for {commodity} in {district}"])
        modals = [_num(r["modal_price"]) for r in rows]
        trend = "rising" if modals[-1] > modals[0] else "falling" if modals[-1] < modals[0] else "flat"
        facts = [Fact(key="days", value=days)]
        facts += [Fact(key=f"modal_price:{r['date']}", value=_num(r["modal_price"]), source_ids=[0]) for r in rows]
        facts.append(Fact(key="trend", value=trend, source_ids=[0]))
        return ToolResult(facts=facts, sources=[_table("mandi_prices")])

    def get_msp(self, commodity: str, season: str | None = None) -> ToolResult:
        rows = [
            r for r in self.data["msp_procurement"]
            if r["commodity"] == commodity.lower() and (not season or r["season"].startswith(season.lower()))
        ]
        if not rows:
            return ToolResult(status="not_listed", caveats=[f"no MSP record for {commodity}"])
        row = rows[0]
        facts = [
            Fact(key="commodity", value=row["commodity"]),
            Fact(key="season", value=row["season"]),
            Fact(key="msp_rs_per_quintal", value=_num(row["msp_rs_per_quintal"]), source_ids=[0]),
        ]
        if row["coop_procurement_rate_rs_per_quintal"]:
            facts.append(Fact(key="coop_procurement_rate_rs_per_quintal", value=_num(row["coop_procurement_rate_rs_per_quintal"]), source_ids=[0]))
        return ToolResult(facts=facts, sources=[_table("msp_procurement")])

    # --- weather and inputs -------------------------------------------------
    def get_weather(self, district: str, date: str | None = None) -> ToolResult:
        doc = self.data["weather"].get(district.lower())
        if doc is None:
            return ToolResult(status="not_listed", caveats=[f"no weather feed for {district}"])
        day = date or (TODAY + timedelta(days=1)).isoformat()
        record = next((r for r in doc["forecast"] if r["date"] == day), None)
        caveats = []
        if record is None and day == TODAY.isoformat():
            # The feed starts tomorrow: "today" gets the first forecast day, said in a caveat.
            record = min((r for r in doc["forecast"] if r["date"] > day), key=lambda r: r["date"], default=None)
            if record is not None:
                caveats.append(f"no forecast for today ({day}); this is for {record['date']}")
                day = record["date"]
        if record is None:
            return ToolResult(status="not_listed", caveats=[f"no forecast for {district} on {day}"])
        facts = [
            Fact(key="district", value=doc["district"]),
            Fact(key="date", value=day),
            Fact(key="rain_probability_pct", value=record["rain_probability_pct"], unit="%", source_ids=[0]),
            Fact(key="rain_mm", value=record["rain_mm"], unit="mm", source_ids=[0]),
            Fact(key="wind_kmph", value=record["wind_kmph"], unit="kmph", source_ids=[0]),
        ]
        source = Source(type="feed", name="weather", file=f"{district.lower()}.json", as_of=day)
        return ToolResult(facts=facts, sources=[source], caveats=caveats)

    def _resolve(self, name: str) -> dict | None:
        key = name.lower()
        for row in self.data["chemicals"]:
            aliases = [alias.lower() for alias in row["aliases"].split("|")]
            if key == row["chemical"].lower() or key in aliases:
                return row
        return None

    def get_chemical(self, name: str) -> ToolResult:
        row = self._resolve(name)
        if row is None:
            return ToolResult(status="not_listed", caveats=[f"unknown chemical {name}"])
        facts = [
            Fact(key="chemical", value=row["chemical"]),
            Fact(key="status", value=row["status"]),
            Fact(key="type", value=row["type"]),
        ]
        return ToolResult(facts=facts, sources=[_table("chemicals")])

    def get_dose_limit(self, chemical: str, crop: str, target: str | None = None) -> ToolResult:
        row = self._resolve(chemical)
        resolved = row["chemical"] if row else chemical
        rows = [
            r for r in self.data["dose_limits"]
            if r["chemical"].lower() == resolved.lower() and r["crop"] == crop.lower()
            and (not target or r["target"] == target.lower())
        ]
        if not rows:
            return ToolResult(status="not_listed", caveats=[f"no dose row for {resolved} on {crop}"])
        facts = []
        for r in rows:
            facts += [
                Fact(key="chemical", value=r["chemical"]),
                Fact(key="crop", value=r["crop"]),
                Fact(key="target", value=r["target"]),
                Fact(key="max_dose_per_acre", value=_num(r["max_dose_per_acre"]), unit=r["dose_unit"], source_ids=[0]),
                Fact(key="water_litres_per_acre", value=_num(r["water_litres_per_acre"]), source_ids=[0]),
                Fact(key="pre_harvest_interval_days", value=_num(r["pre_harvest_interval_days"]), source_ids=[0]),
                Fact(key="max_sprays_per_season", value=_num(r["max_sprays_per_season"]), source_ids=[0]),
            ]
        return ToolResult(facts=facts, sources=[_table("dose_limits")])

    def glossary_lookup(self, term: str, language: str | None = None) -> ToolResult:
        row = next(
            (r for r in self.data["glossary"] if term.lower() in (r["term"].lower(), r["romanised"].lower())),
            None,
        )
        if row is None:
            return ToolResult(status="not_listed")
        facts = [Fact(key=key, value=row[key]) for key in ("term", "language", "romanised", "english", "category")]
        return ToolResult(facts=facts, sources=[_table("glossary")])

    # --- supply -------------------------------------------------------------
    def get_cold_storage(self, district: str, crop: str | None = None) -> ToolResult:
        rows = [
            r for r in self.data["cold_storage"]
            if district.lower() in (r["district"].lower(), r["location"].lower())
            and (not crop or crop.lower() in r["suitable_for"])
        ]
        if not rows:
            return ToolResult(status="not_listed", caveats=[f"no cold storage in {district}"])
        facts = [Fact(key="facility_count", value=len(rows))]
        caveats = []
        for r in rows:
            prefix = f"facility:{r['facility_id']}"
            facts += [
                Fact(key=f"{prefix}:name", value=r["name"]),
                Fact(key=f"{prefix}:location", value=r["location"]),
                Fact(key=f"{prefix}:free_quintal", value=_num(r["free_quintal"]), source_ids=[0]),
                Fact(key=f"{prefix}:rate_rs_per_quintal_per_month", value=_num(r["rate_rs_per_quintal_per_month"]), source_ids=[0]),
            ]
            if _num(r["free_quintal"]) <= 0:
                caveats.append(f"{r['name']} has no free capacity")
        return ToolResult(facts=facts, sources=[_table("cold_storage")], caveats=caveats)

    def get_depot_stock(self, item: str, district: str | None = None) -> ToolResult:
        depots = {d["depot_id"]: d for d in self.data["depots"]}
        rows = [
            r for r in self.data["depot_inventory"]
            if item.lower() in r["item_name"].lower()
            and (not district or depots[r["depot_id"]]["district"].lower() == district.lower())
        ]
        if not rows:
            return ToolResult(status="not_listed", caveats=[f"no depot stock for {item}"])
        facts = [Fact(key="stock_count", value=len(rows))]
        caveats = []
        for r in rows:
            prefix = f"stock:{r['depot_id']}:{r['item_id']}"
            facts += [
                Fact(key=f"{prefix}:depot_name", value=depots[r["depot_id"]]["name"]),
                Fact(key=f"{prefix}:item_name", value=r["item_name"]),
                Fact(key=f"{prefix}:qty_available", value=_num(r["qty_available"]), source_ids=[0]),
                Fact(key=f"{prefix}:price_rs_per_unit", value=_num(r["price_rs_per_unit"]), source_ids=[0]),
            ]
            if r["next_restock_date"]:
                facts.append(Fact(key=f"{prefix}:next_restock_date", value=r["next_restock_date"]))
            if _num(r["qty_available"]) == 0:
                caveats.append(f"{r['item_name']} is out of stock at {r['depot_id']}")
        return ToolResult(facts=facts, sources=[_table("depot_inventory")], caveats=caveats)

    # --- the caller's own rows (RLS in the real service) ---------------------
    def _mine(self, table: str) -> list[dict]:
        return [r for r in self.data[table] if r["farmer_id"] == self.farmer_id]

    def get_my_orders(self, status: str | None = None) -> ToolResult:
        rows = [r for r in self._mine("orders") if not status or r["status"] == status]
        if not rows:
            return ToolResult(status="empty", caveats=["no orders found"])
        facts = [Fact(key="order_count", value=len(rows))]
        for r in rows:
            prefix = f"order:{r['order_id']}"
            for key in ("status", "ordered_on", "expected_delivery", "delivered_on", "payment_mode", "delay_reason"):
                if r[key]:
                    facts.append(Fact(key=f"{prefix}:{key}", value=r[key]))
            facts.append(Fact(key=f"{prefix}:item", value=r["item_name"]))
            if r["status"] in ("placed", "packed", "dispatched") and r["expected_delivery"]:
                late = (TODAY - date.fromisoformat(r["expected_delivery"])).days
                if late > 0:
                    facts.append(Fact(key=f"{prefix}:days_late", value=late, unit="days"))
            facts.append(Fact(key=f"{prefix}:amount_rs", value=_num(r["amount_rs"]), source_ids=[0]))
        return ToolResult(facts=facts, sources=[_table("orders")])

    def get_my_loans(self, status: str | None = None) -> ToolResult:
        rows = self._mine("loans")
        if not rows:
            return ToolResult(status="empty", caveats=["no loans found"])
        facts = [Fact(key="loan_count", value=len(rows))]
        for r in rows:
            prefix = f"loan:{r['loan_id']}"
            facts += [
                Fact(key=f"{prefix}:type", value=r["type"]),
                Fact(key=f"{prefix}:status", value=r["status"]),
                Fact(key=f"{prefix}:outstanding_rs", value=_num(r["outstanding_rs"]), source_ids=[0]),
                Fact(key=f"{prefix}:next_due_date", value=r["next_due_date"]),
                Fact(key=f"{prefix}:next_due_amount_rs", value=_num(r["next_due_amount_rs"]), source_ids=[0]),
                Fact(key=f"{prefix}:days_overdue", value=_num(r["days_overdue"]), source_ids=[0]),
            ]
        return ToolResult(facts=facts, sources=[_table("loans")])

    def get_my_ledger(self, days: int | None = None) -> ToolResult:
        rows = sorted(self._mine("ledger"), key=lambda r: (r["date"], r["txn_id"]), reverse=True)
        if not rows:
            return ToolResult(status="empty", caveats=["no ledger entries found"])
        facts = [
            Fact(key="txn_count", value=len(rows)),
            Fact(key="member_account_balance_rs", value=_num(rows[0]["member_account_balance_rs"]), source_ids=[0]),
        ]
        for r in rows:
            prefix = f"txn:{r['txn_id']}"
            facts += [
                Fact(key=f"{prefix}:date", value=r["date"]),
                Fact(key=f"{prefix}:type", value=r["type"]),
                Fact(key=f"{prefix}:amount_rs", value=_num(r["amount_rs"]), source_ids=[0]),
                Fact(key=f"{prefix}:description", value=r["description"]),
            ]
        return ToolResult(facts=facts, sources=[_table("ledger")])

    def get_farmer_loans(self, farmer_id: str) -> ToolResult:
        """Officer view: rows only for farmers in the officer's district (RLS in the service)."""

        farmer = next((f for f in self.data["farmers"] if f["farmer_id"] == farmer_id), None)
        if self.role != "field_officer" or farmer is None or farmer["district"] != self.district:
            return ToolResult(status="empty", caveats=["no loans found"])
        saved, self.farmer_id = self.farmer_id, farmer_id
        try:
            return self.get_my_loans()
        finally:
            self.farmer_id = saved

    def create_ticket(self, domain: str, reason_rule: str, question: str, language: str | None = None,
                      context: dict | None = None) -> ToolResult:
        experts = [s for s in self.data["staff"] if s["role"] == "expert" and domain in s["domains"].split("|")]
        speaking = [s for s in experts if language and language in s["languages"].split("|")]
        expert = (speaking or experts or [{"staff_id": None}])[0]["staff_id"]
        ticket = {
            "ticket_id": f"TKT-{len(self.tickets) + 1:05d}", "farmer_id": self.farmer_id, "domain": domain,
            "reason_rule": reason_rule, "language": language, "question": question,
            "assigned_expert_id": expert, "status": "open", "context": context or {},
        }
        self.tickets.append(ticket)
        return ToolResult(facts=[
            Fact(key="ticket_id", value=ticket["ticket_id"]),
            Fact(key="status", value="open"),
            Fact(key="domain", value=domain),
        ])

    def get_my_claims(self, status: str | None = None) -> ToolResult:
        rows = self._mine("insurance_claims")
        if not rows:
            return ToolResult(status="empty", caveats=["no insurance claims found"])
        facts = [Fact(key="claim_count", value=len(rows))]
        for r in rows:
            prefix = f"claim:{r['claim_id']}"
            facts += [Fact(key=f"{prefix}:crop", value=r["crop"]), Fact(key=f"{prefix}:status", value=r["status"])]
            if r["approved_amount_rs"]:
                facts.append(Fact(key=f"{prefix}:approved_amount_rs", value=_num(r["approved_amount_rs"]), source_ids=[0]))
            if r["paid_on"]:
                facts.append(Fact(key=f"{prefix}:paid_on", value=r["paid_on"]))
        return ToolResult(facts=facts, sources=[_table("insurance_claims")])

    def get_my_subsidies(self, status: str | None = None) -> ToolResult:
        rows = self._mine("subsidy_applications")
        if not rows:
            return ToolResult(status="empty", caveats=["no subsidy applications found"])
        facts = [Fact(key="application_count", value=len(rows))]
        for r in rows:
            prefix = f"application:{r['application_id']}"
            facts += [Fact(key=f"{prefix}:scheme_id", value=r["scheme_id"]), Fact(key=f"{prefix}:status", value=r["status"])]
            if r["subsidy_rs"]:
                facts.append(Fact(key=f"{prefix}:subsidy_rs", value=_num(r["subsidy_rs"]), source_ids=[0]))
            if r["note"]:
                facts.append(Fact(key=f"{prefix}:note", value=r["note"]))
        return ToolResult(facts=facts, sources=[_table("subsidy_applications")])


class FakeKnowledge:
    """Fake rag-service: returns the given chunks, or no_knowledge."""

    def __init__(self, results: list[dict] | None = None, best_score: float = 0.8):
        self.results = results or []
        self.best_score = best_score
        self.calls: list[dict] = []

    def search(self, query, k=None, include_superseded=False, domain=None):
        self.calls.append({"query": query, "domain": domain, "include_superseded": include_superseded})
        if not self.results:
            return {"status": "no_knowledge", "best_score": 0.0, "results": []}
        return {"status": "ok", "best_score": self.best_score, "results": self.results}


def pack_reference(data: dict) -> dict:
    """The /reference/safety payload, built from (a copy of) the raw pack."""

    aliases = []
    for row in data["chemicals"]:
        aliases += [{"alias": alias, "chemical": row["chemical"]} for alias in row["aliases"].split("|") if alias]
    for row in data["glossary"]:
        if row["category"] == "chemical":
            match = next((c["chemical"] for c in data["chemicals"] if row["english"].startswith(c["chemical"])), None)
            if match:
                aliases += [{"alias": row["term"], "chemical": match}, {"alias": row["romanised"], "chemical": match}]
    doses = [
        {**row, "max_dose_per_acre": float(row["max_dose_per_acre"]),
         "water_litres_per_acre": float(row["water_litres_per_acre"]),
         "pre_harvest_interval_days": int(row["pre_harvest_interval_days"]),
         "max_sprays_per_season": int(row["max_sprays_per_season"])}
        for row in data["dose_limits"]
    ]
    return {"chemicals": data["chemicals"], "aliases": aliases, "dose_limits": doses}


class LocalSafety:
    """safety-service checks run in-process, on the same pack copy as the tools."""

    def __init__(self, identity: dict, data: dict | None = None):
        from kv_safety.reference import Reference

        self.claims = {"sub": identity.get("user_id"), **identity}
        self.reference = Reference.from_payload(pack_reference(data or _pack()))
        self.calls: list[tuple[str, dict]] = []

    def check_input(self, body: dict):
        from kv_safety.checks import check_input

        self.calls.append(("input", body))
        return check_input(body["text"], body["language"], body["intents"], body["slots"], self.claims, self.reference)

    def check_output(self, body: dict):
        from kv_safety.checks import check_output

        self.calls.append(("output", body))
        return check_output(body, self.claims, self.reference)


class AllowAll:
    """Safety stub for tests that exercise agents only."""

    def check_input(self, body):
        from common.models import Verdict

        return Verdict(verdict="PASS")

    check_output = check_input


class LocalVision:
    """vision-service quality check run in-process (needs OpenCV)."""

    def __init__(self):
        spec = importlib.util.spec_from_file_location(
            "kv_quality", ROOT / "services" / "vision-service" / "app" / "quality.py"
        )
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.calls = 0

    def quality(self, image: bytes) -> dict:
        self.calls += 1
        return self.module.assess(image)


def ask_photo(image: bytes, text: str, identity: dict, tools=None, knowledge=None, vision=None,
              language_hint: str | None = None) -> dict:
    """Run a photo question through the pipeline (the gateway sends the image base64)."""

    import base64

    from kv_orchestrator.graph import build_graph

    initial = {
        "request_id": "test",
        "identity": identity,
        "input": {"mode": "photo", "text": text, "image_b64": base64.b64encode(image).decode("ascii"),
                  "language_hint": language_hint},
        "language": identity.get("language") or "en",
        "trace": [],
        "rewrites": 0,
    }
    safety = LocalSafety(identity, tools.data if isinstance(tools, PackTools) else None)
    return build_graph(tools, knowledge, None, safety, vision).invoke(initial)["response"]


def farmer(farmer_id: str, district: str, language: str = "en") -> dict:
    return {"user_id": farmer_id, "role": "farmer", "district": district, "language": language}


def ask(text: str, identity: dict, tools=None, knowledge=None, safety=None) -> dict:
    """Run the full LangGraph pipeline (with the real safety rules) and return the response."""

    from kv_orchestrator.graph import build_graph

    if safety is None:
        safety = LocalSafety(identity, tools.data if isinstance(tools, PackTools) else None)
    initial = {
        "request_id": "test",
        "identity": identity,
        "input": {"mode": "text", "text": text},
        "language": identity.get("language") or "en",
        "trace": [],
        "rewrites": 0,
    }
    return build_graph(tools, knowledge, None, safety).invoke(initial)["response"]


def trace_agents(response: dict) -> list[str]:
    return [step["detail"]["agent"] for step in response["trace"] if step["step"] == "agent"]
