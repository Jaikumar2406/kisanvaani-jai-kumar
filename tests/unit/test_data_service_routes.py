"""The data-service app must import: a bad route definition stops the whole service."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("psycopg")
pytest.importorskip("redis")

ROOT = Path(__file__).resolve().parents[2]


def _data_service_main():
    if "kv_data_app" not in sys.modules:
        app_dir = ROOT / "services" / "data-service" / "app"
        spec = importlib.util.spec_from_file_location("kv_data_app", app_dir / "__init__.py",
                                                      submodule_search_locations=[str(app_dir)])
        package = importlib.util.module_from_spec(spec)
        sys.modules["kv_data_app"] = package
        spec.loader.exec_module(package)
    return importlib.import_module("kv_data_app.main")


def test_app_imports_with_admin_and_event_routes():
    paths = {route.path for route in _data_service_main().app.routes}
    assert {"/admin/overview", "/events/safety", "/me/records", "/expert/tickets"} <= paths
