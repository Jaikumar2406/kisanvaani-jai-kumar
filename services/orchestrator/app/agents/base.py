"""Agent context and shared helpers.

Agents are plain functions that receive one :class:`AgentContext`. They pick
their own tools in code; they never call another agent directly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from common.models import ToolResult

from .schemas import AgentResult


@dataclass
class AgentContext:
    tool_client: object | None
    knowledge_client: object | None
    identity: dict
    slots: dict
    text: str = ""
    language: str = "en"
    prior_results: list[AgentResult] = field(default_factory=list)
    # Set when another agent asked for this run through the a2a router.
    ask: str | None = None

    @property
    def role(self) -> str:
        return str(self.identity.get("role") or "")

    @property
    def district(self) -> str | None:
        return self.slots.get("district") or self.identity.get("district")

    @property
    def crop(self) -> str | None:
        return self.slots.get("crop") or self.slots.get("commodity")

    def tool(self, name: str, args: dict) -> ToolResult:
        if self.tool_client is None:
            return ToolResult(status="error", caveats=["tools unavailable"])
        return self.tool_client.call(name, args)

    def prior(self, *agents: str) -> list[AgentResult]:
        names = set(agents)
        return [result for result in self.prior_results if result.agent in names]

    def prior_facts(self, *agents: str) -> dict:
        values: dict = {}
        for result in self.prior(*agents):
            for fact in result.facts:
                values[fact.key] = fact.value
        return values


def add_tool(facts: list, sources: list, tool_result: ToolResult) -> None:
    """Append a tool's facts and sources, shifting source ids past existing sources."""

    offset = len(sources)
    for fact in tool_result.facts:
        facts.append(fact.model_copy(update={"source_ids": [i + offset for i in fact.source_ids]}))
    sources.extend(tool_result.sources)


def result_from_tool(
    agent: str,
    tool_result: ToolResult,
    *,
    confidence: float = 1.0,
    caveat_confidence: float = 0.8,
    requests=None,
) -> AgentResult:
    """Wrap a tool result in the common agent shape without inventing facts."""

    status = "ok" if tool_result.status == "ok" else "cannot_answer"
    return AgentResult(
        agent=agent,
        status=status,
        facts=tool_result.facts,
        sources=tool_result.sources,
        caveats=tool_result.caveats,
        confidence=caveat_confidence if tool_result.caveats else confidence,
        requests=list(requests or []),
    )
