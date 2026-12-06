"""Structured logs: one JSON line per event on stdout, shared by the services.

Only the fields named in ALLOWED can be written, so a question, an answer, a
name or a phone number cannot reach the logs even by mistake. Long digit runs
(phone numbers) are masked in whatever text is left. A request keeps the same
request_id across the gateway, the orchestrator and data-service.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone

ALLOWED = (
    "event", "request_id", "method", "path", "status", "duration_ms", "role", "user",
    "outcome", "rule_id", "language", "intents", "agents", "ticket", "llm_calls",
    "photo_diagnosis", "reason", "action", "resource", "error",
)
DIGITS = re.compile(r"\d{7,}")

_logger = logging.getLogger("kisanvaani")
_service = "service"


class _StdoutHandler(logging.StreamHandler):
    """Writes to whatever sys.stdout is now (containers, tests that capture output)."""

    @property
    def stream(self):
        return sys.stdout

    @stream.setter
    def stream(self, value):
        pass


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(getattr(record, "fields", {}), ensure_ascii=False, default=str)


def setup(service: str) -> None:
    """Send events to stdout as JSON (call once at service start)."""

    global _service
    _service = service
    if not any(getattr(handler, "_kv", False) for handler in _logger.handlers):
        handler = _StdoutHandler()
        handler.setFormatter(_JsonFormatter())
        handler._kv = True  # type: ignore[attr-defined]
        _logger.addHandler(handler)
    _logger.setLevel(logging.INFO)
    _logger.propagate = False


def _clean(value):
    if isinstance(value, str):
        return DIGITS.sub(lambda match: match.group(0)[:2] + "X" * (len(match.group(0)) - 4) + match.group(0)[-2:], value)[:200]
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value][:20]
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return _clean(str(value))


def fields(event: str, **values) -> dict:
    """The line that would be written: allowed keys only, masked, without empty values."""

    line = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "service": _service, "event": event}
    for key, value in values.items():
        if key in ALLOWED and value not in (None, "", [], {}):
            # A request id is random hex: kept whole so lines can be matched across services.
            line[key] = str(value)[:64] if key == "request_id" else _clean(value)
    return line


def log_event(event: str, level: int = logging.INFO, **values) -> None:
    _logger.log(level, event, extra={"fields": fields(event, **values)})
