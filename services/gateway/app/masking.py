"""PII masking used before anything is logged."""

from __future__ import annotations

import re


def mask_name(name: str | None) -> str:
    if not name:
        return ""
    return " ".join(part[:1] + "***" for part in name.split())


def mask_phone(phone: str | None) -> str:
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "X" * len(digits)
    return digits[:2] + "X" * (len(digits) - 4) + digits[-2:]
