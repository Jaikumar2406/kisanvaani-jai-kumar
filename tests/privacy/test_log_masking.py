"""Names and phone numbers are masked before anything is logged (P16)."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATH = ROOT / "services" / "gateway" / "app" / "masking.py"


def _load():
    spec = importlib.util.spec_from_file_location("kv_masking", PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


masking = _load()


def test_phone_is_masked_and_keeps_no_full_number():
    masked = masking.mask_phone("+91 7000000001")
    digits = re.sub(r"\D", "", masked)
    assert digits != "917000000001"
    assert "7000000001" not in masked
    assert masked.startswith("91")
    assert masked.endswith("01")


def test_name_is_masked_and_keeps_no_full_word():
    masked = masking.mask_name("Ramesh Patel")
    assert "Ramesh" not in masked
    assert "Patel" not in masked
    assert masked == "R*** P***"


def test_empty_values_stay_empty():
    assert masking.mask_name(None) == ""
    assert masking.mask_phone("") == ""


def test_short_phone_is_hidden_completely():
    assert masking.mask_phone("12") == "XX"
