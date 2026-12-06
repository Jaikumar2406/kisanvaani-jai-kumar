"""Safety tests reuse the pack-backed harness from tests/unit."""

import sys
from pathlib import Path

import pytest

UNIT_DIR = Path(__file__).resolve().parents[1] / "unit"
if str(UNIT_DIR) not in sys.path:
    sys.path.insert(0, str(UNIT_DIR))

from _pack_tools import _pack, load_safety, pack_reference  # noqa: E402

load_safety()

from kv_safety.reference import Reference  # noqa: E402


@pytest.fixture
def ref() -> Reference:
    return Reference.from_payload(pack_reference(_pack()))


@pytest.fixture
def farmer_claims() -> dict:
    return {"sub": "F0001", "user_id": "F0001", "role": "farmer", "district": "Indore"}
