"""Shared agent contracts (AGENT_DESIGN section 2)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from common.models import Fact, Source

AgentStatus = Literal["ok", "needs_info", "cannot_answer", "escalate"]


class A2ARequest(BaseModel):
    """One agent asking another for facts. The orchestrator carries the message."""

    to: str
    ask: str
    args: dict = Field(default_factory=dict)


class AgentResult(BaseModel):
    """What every specialist returns. Numbers live only inside ``facts``."""

    agent: str
    status: AgentStatus
    facts: list[Fact] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    confidence: float = 0.0
    requests: list[A2ARequest] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)

    # Internal bookkeeping for the a2a router; never shown in the API response.
    depth: int = 0
