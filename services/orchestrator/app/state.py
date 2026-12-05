"""RunState and AgentResult for the orchestrator graph."""

from __future__ import annotations

from typing import Literal, TypedDict

from pydantic import BaseModel, Field

from common.models import Fact, Source


class AgentResult(BaseModel):
    agent: str
    status: Literal["ok", "needs_info", "cannot_answer", "escalate"]
    facts: list[Fact] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    missing: list[str] = Field(default_factory=list)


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
    outcome: str
    confidence: float
    needs_info: list[str]
    verdict: dict
    trace: list[dict]
    response: dict
