"""Smoke test that the registry imports and parses typed tool args."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "services" / "data-service" / "app"


def _load_registry():
    spec = importlib.util.spec_from_file_location(
        "kv_data_service", APP_DIR / "__init__.py", submodule_search_locations=[str(APP_DIR)]
    )
    package = importlib.util.module_from_spec(spec)
    sys.modules["kv_data_service"] = package
    spec.loader.exec_module(package)
    return importlib.import_module("kv_data_service.tools.registry")


registry = _load_registry()


def test_registry_lists_all_m2b_tools():
    for name in (
        "get_msp",
        "get_weather",
        "get_chemical",
        "get_dose_limit",
        "glossary_lookup",
        "get_depot",
        "get_depot_stock",
        "get_cold_storage",
        "get_schemes",
        "get_my_bookings",
        "get_my_loans",
        "get_my_ledger",
        "get_my_claims",
        "get_my_subsidies",
    ):
        assert name in registry.TOOL_NAMES


def test_weather_args_parse_iso_date():
    parsed = registry.WeatherArgs(district="Indore", date="2026-12-02")
    assert parsed.date.isoformat() == "2026-12-02"
