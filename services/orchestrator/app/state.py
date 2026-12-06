"""RunState for the orchestrator graph. AgentResult lives with the agents."""

from __future__ import annotations

from typing import TypedDict

from common.models import Fact, Source

from .agents.schemas import AgentResult


class RunState(TypedDict, total=False):
    request_id: str
    identity: dict
    jwt: str
    input: dict
    language: str
    intents: list[str]
    slots: dict
    plan: list[str]
    results: list[AgentResult]
    facts: list[Fact]
    sources: list[Source]
    caveats: list[str]
    answer_text: str
    rewrites: int
    photo: dict
    outcome: str
    confidence: float
    needs_info: list[str]
    verdict: dict
    trace: list[dict]
    response: dict
