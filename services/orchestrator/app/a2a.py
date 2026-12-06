"""Agent-to-agent router (AGENT_DESIGN section 4).

Agents never call each other. They return ``requests``; this module runs the
target, records the hop in the trace, and runs the requester once more with the
new result in its context. Depth and call limits stop runaway loops.
"""

from __future__ import annotations

from .agents.base import AgentContext
from .agents.registry import run_agent
from .agents.schemas import AgentResult
from . import trace as trace_helpers

MAX_DEPTH = 2
MAX_CALLS = 4

ALLOWED_TARGETS = {
    "inputs_spraying": {"weather"},
    "crop_health": {"inputs_spraying"},
    # Sell-or-store needs storage space and the farmer's next loan due date.
    "market": {"supply_chain", "finance"},
    "finance": {"schemes"},
}


def _source_key(source) -> str:
    return "|".join(
        str(value)
        for value in (
            source.type,
            source.name,
            source.file,
            source.as_of,
            source.section,
            source.page,
            source.doc_id,
        )
    )


def merge_results(base: AgentResult, extra: AgentResult) -> AgentResult:
    """Keep the first result's facts and add only new facts from the rerun."""

    sources = list(base.sources)
    positions: dict[int, int] = {}
    known = {_source_key(source): index for index, source in enumerate(sources)}
    for index, source in enumerate(extra.sources):
        key = _source_key(source)
        if key in known:
            positions[index] = known[key]
        else:
            positions[index] = len(sources)
            known[key] = positions[index]
            sources.append(source)

    facts = list(base.facts)
    seen = {(fact.key, str(fact.value), fact.unit) for fact in facts}
    for fact in extra.facts:
        key = (fact.key, str(fact.value), fact.unit)
        if key in seen:
            continue
        seen.add(key)
        facts.append(
            fact.model_copy(
                update={"source_ids": [positions.get(i, i) for i in fact.source_ids]}
            )
        )

    status = extra.status if extra.status != "needs_info" else base.status
    if base.status == "escalate" or extra.status == "escalate":
        status = "escalate"

    return AgentResult(
        agent=base.agent,
        status=status,
        facts=facts,
        sources=sources,
        caveats=list(dict.fromkeys(base.caveats + extra.caveats)),
        confidence=min(base.confidence, extra.confidence),
        requests=[],
        missing=list(dict.fromkeys(base.missing + extra.missing)),
        depth=base.depth,
    )


def _context_with(
    ctx: AgentContext,
    slots: dict,
    prior: list[AgentResult],
    ask: str | None = None,
) -> AgentContext:
    return AgentContext(
        tool_client=ctx.tool_client,
        knowledge_client=ctx.knowledge_client,
        identity=ctx.identity,
        slots=slots,
        text=ctx.text,
        language=ctx.language,
        prior_results=prior,
        ask=ask,
    )


def _existing(results: list[AgentResult], name: str, skip: int) -> tuple[int, AgentResult] | None:
    for index, result in enumerate(results):
        if index != skip and result.agent == name:
            return index, result
    return None


def run_a2a(
    results: list[AgentResult],
    ctx: AgentContext,
    trace: list[dict] | None = None,
) -> list[AgentResult]:
    trace = trace if trace is not None else []
    results = list(results)
    calls = 0
    index = 0
    # Slots and ask each result was produced with, so a rerun sees the same inputs.
    run_inputs: dict[int, tuple[dict, str | None]] = {
        i: (ctx.slots, ctx.ask) for i in range(len(results))
    }

    while index < len(results):
        result = results[index]
        slots, ask = run_inputs[index]
        answered = False
        for request in result.requests:
            if calls >= MAX_CALLS:
                trace_helpers.ignored(trace, result.agent, request, "max_calls")
                continue
            if request.to not in ALLOWED_TARGETS.get(result.agent, set()):
                trace_helpers.ignored(trace, result.agent, request, "target_not_allowed")
                continue
            if result.depth >= MAX_DEPTH:
                trace_helpers.ignored(trace, result.agent, request, "max_depth")
                continue

            if _existing(results, request.to, index) is not None:
                # The planner already ran the target; its facts are in context.
                trace_helpers.ignored(trace, result.agent, request, "already_ran")
                answered = True
                continue

            calls += 1
            trace_helpers.hop(trace, result.agent, request, result.depth + 1)
            target_slots = dict(slots)
            target_slots.update({key: value for key, value in request.args.items() if value})
            target_prior = list(ctx.prior_results) + list(results)
            target = run_agent(
                request.to,
                _context_with(ctx, target_slots, target_prior, ask=request.ask),
            )
            target = target.model_copy(update={"depth": result.depth + 1})
            run_inputs[len(results)] = (target_slots, request.ask)
            results.append(target)
            trace_helpers.agent(trace, target.agent, target)
            answered = True

        if answered:
            # Run the requester once more with every answer in its context.
            prior = list(ctx.prior_results) + list(results)
            rerun = run_agent(result.agent, _context_with(ctx, slots, prior, ask=ask))
            rerun = rerun.model_copy(update={"depth": result.depth, "requests": []})
            result = merge_results(result, rerun)
            trace_helpers.agent(trace, f"{result.agent} (rerun)", result)

        results[index] = result.model_copy(update={"requests": []})
        index += 1

    return results
