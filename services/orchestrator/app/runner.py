"""Run a plan: agents first, then their a2a hops, then merge the facts."""

from __future__ import annotations

from common.models import Fact, Source

from . import trace as trace_helpers
from .a2a import run_a2a
from .agents.base import AgentContext
from .agents.registry import run_agent
from .agents.schemas import AgentResult


def _dedupe_sources(sources: list[Source]) -> list[Source]:
    seen: set[tuple] = set()
    unique: list[Source] = []
    for source in sources:
        key = (
            source.type,
            source.name,
            source.file,
            source.as_of,
            source.section,
            source.page,
            source.doc_id,
        )
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique


def _dedupe_facts(facts: list[Fact]) -> list[Fact]:
    seen: set[tuple] = set()
    unique: list[Fact] = []
    for fact in facts:
        key = (fact.key, str(fact.value), fact.unit, tuple(fact.source_ids))
        if key not in seen:
            seen.add(key)
            unique.append(fact)
    return unique


def run_plan(plan: list[str], ctx: AgentContext, trace: list[dict] | None = None) -> dict:
    trace = trace if trace is not None else []
    results: list[AgentResult] = []

    for name in plan:
        result = run_agent(name, ctx)
        trace_helpers.agent(trace, result.agent, result)
        results.append(result)

    results = run_a2a(results, ctx, trace)

    facts = _dedupe_facts([fact for result in results for fact in result.facts])
    sources = _dedupe_sources([source for result in results for source in result.sources])
    caveats = list(dict.fromkeys(caveat for result in results for caveat in result.caveats))
    confidences = [result.confidence for result in results]
    confidence = min(confidences) if confidences else 0.0

    trace_helpers.add(
        trace,
        "run_agents",
        {
            "agents": [result.agent for result in results],
            "statuses": {result.agent: result.status for result in results},
        },
    )
    return {
        "results": results,
        "facts": facts,
        "sources": sources,
        "caveats": caveats,
        "confidence": confidence,
        "trace": trace,
    }
