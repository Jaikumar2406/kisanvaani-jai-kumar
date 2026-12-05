"""Safety gate stubs for M3. Real rules S01-S20 arrive in M7."""

from __future__ import annotations

from common.models import Verdict


def check_input(text: str) -> Verdict:
    return Verdict(verdict="PASS")


def check_output(draft: str, facts: list, sources: list) -> Verdict:
    return Verdict(verdict="PASS")
