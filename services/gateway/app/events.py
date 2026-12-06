"""Safety events for the admin dashboard (P43).

After an answer, each non-pass safety verdict in its trace is recorded through
data-service: stage, rule, verdict, outcome and language only, never the
question. Recording is best effort and never changes or delays the answer's
result beyond a short timeout.
"""

from __future__ import annotations

import httpx

from .config import get_settings

STAGES = {"safety_input": "input", "safety_output": "output"}


def events_from(answer: dict) -> list[dict]:
    events = []
    for step in answer.get("trace") or []:
        stage = STAGES.get(step.get("step"))
        detail = step.get("detail") or {}
        if stage and detail.get("verdict") and detail["verdict"] != "PASS":
            events.append({
                "stage": stage,
                "rule_id": detail.get("rule_id"),
                "verdict": detail["verdict"],
                "outcome": answer.get("outcome"),
                "language": answer.get("language"),
            })
    return events


async def record_safety(answer: dict, token: str) -> None:
    events = events_from(answer)
    if not events:
        return
    url = f"{get_settings().data_service_url}/events/safety"
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            for event in events:
                await client.post(url, json=event, headers={"Authorization": f"Bearer {token}"})
    except httpx.HTTPError:
        pass  # the farmer's answer matters more than the log line
