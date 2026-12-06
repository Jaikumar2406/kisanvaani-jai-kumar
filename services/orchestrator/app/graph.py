"""LangGraph pipeline: understand -> safety -> plan -> agents -> compose -> safety.

M3 uses template answers and stub safety; the graph shape already matches LLD 4.2.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from common.models import Fact, Source

from .agents.market import run_market
from .agents.supply import run_supply
from .agents.knowledge import run_knowledge, wants_history
from .composer import compose as compose_answer
from .plan import plan_agents
from .safety import check_input, check_output
from .state import RunState
from .understand import understand

AGENTS = {"market": run_market, "supply_chain": run_supply}


def _dedupe_sources(sources: list[Source]) -> list[Source]:
    seen: set[tuple] = set()
    unique: list[Source] = []
    for source in sources:
        key = (source.type, source.name, source.file, source.as_of)
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique


def build_graph(tool_client, knowledge_client=None):
    def understand_node(state: RunState) -> dict:
        text = (state.get("input") or {}).get("text", "")
        hint = (state.get("input") or {}).get("language_hint")
        result = understand(text, hint, state.get("identity", {}))
        trace = list(state.get("trace") or [])
        trace.append({"step": "understand", "detail": {"intents": result["intents"], "slots": result["slots"]}})
        return {**result, "trace": trace}

    def safety_input_node(state: RunState) -> dict:
        text = (state.get("input") or {}).get("text", "")
        verdict = check_input(text)
        trace = list(state.get("trace") or [])
        trace.append({"step": "safety_input", "detail": {"verdict": verdict.verdict}})
        return {"verdict": verdict.model_dump(), "trace": trace}

    def plan_node(state: RunState) -> dict:
        plan = plan_agents(state.get("intents", []))
        trace = list(state.get("trace") or [])
        trace.append({"step": "plan", "detail": {"agents": plan}})
        return {"plan": plan, "trace": trace}

    def run_agents_node(state: RunState) -> dict:
        identity = state.get("identity", {})
        slots = state.get("slots", {})
        results = []
        facts: list[Fact] = []
        sources: list[Source] = []
        caveats: list[str] = []
        for name in state.get("plan", []):
            if name == "knowledge":
                text = (state.get("input") or {}).get("text", "")
                result = run_knowledge(
                    knowledge_client,
                    identity,
                    text,
                    include_superseded=wants_history(text),
                    commodity=slots.get("commodity"),
                )
            else:
                result = AGENTS[name](tool_client, identity, slots)
            results.append(result)
            facts.extend(result.facts)
            sources.extend(result.sources)
            caveats.extend(result.caveats)

        confidences = [result.confidence for result in results]
        confidence = min(confidences) if confidences else 0.0
        trace = list(state.get("trace") or [])
        trace.append(
            {
                "step": "run_agents",
                "detail": {"statuses": {result.agent: result.status for result in results}},
            }
        )
        return {
            "results": results,
            "facts": facts,
            "sources": _dedupe_sources(sources),
            "caveats": list(dict.fromkeys(caveats)),
            "confidence": confidence,
            "trace": trace,
        }

    def compose_node(state: RunState) -> dict:
        answer = compose_answer(state)
        trace = list(state.get("trace") or [])
        trace.append({"step": "compose", "detail": {"chars": len(answer)}})
        return {"answer_text": answer, "trace": trace}

    def safety_output_node(state: RunState) -> dict:
        verdict = check_output(state.get("answer_text", ""), state.get("facts", []), state.get("sources", []))
        trace = list(state.get("trace") or [])
        trace.append({"step": "safety_output", "detail": {"verdict": verdict.verdict}})
        return {"verdict": verdict.model_dump(), "trace": trace}

    def finalize_node(state: RunState) -> dict:
        results = state.get("results", [])
        needs_info = [slot for result in results for slot in result.missing]
        verdict = state.get("verdict") or {"verdict": "PASS"}
        response = {
            "query_id": state.get("request_id", ""),
            "outcome": "answered",
            "language": state.get("language", "en"),
            "transcript": None,
            "answer_text": state.get("answer_text", ""),
            "audio_url": None,
            "caveats": state.get("caveats", []),
            "sources": [source.model_dump() for source in state.get("sources", [])],
            "confidence": state.get("confidence", 0.0),
            "verdict": {
                "verdict": verdict.get("verdict", "PASS"),
                "rule_id": verdict.get("rule_id"),
                "action": verdict.get("action"),
            },
            "needs_info": needs_info,
            "referral": None,
            "ticket": None,
            "trace": state.get("trace", []),
        }
        return {"response": response}

    def block_node(state: RunState) -> dict:
        verdict = state.get("verdict") or {}
        response = {
            "query_id": state.get("request_id", ""),
            "outcome": "blocked",
            "language": state.get("language", "en"),
            "answer_text": "That request cannot be answered right now.",
            "caveats": [],
            "sources": [],
            "confidence": 0.0,
            "verdict": {
                "verdict": verdict.get("verdict", "BLOCK"),
                "rule_id": verdict.get("rule_id"),
                "action": verdict.get("action"),
            },
            "needs_info": [],
            "referral": None,
            "ticket": None,
            "trace": state.get("trace", []),
        }
        return {"response": response}

    def route_safety(state: RunState) -> str:
        verdict = state.get("verdict") or {}
        return "pass" if verdict.get("verdict") == "PASS" else "blocked"

    graph = StateGraph(RunState)
    graph.add_node("understand", understand_node)
    graph.add_node("safety_input", safety_input_node)
    graph.add_node("make_plan", plan_node)
    graph.add_node("run_agents", run_agents_node)
    graph.add_node("compose", compose_node)
    graph.add_node("safety_output", safety_output_node)
    graph.add_node("finalize", finalize_node)
    graph.add_node("block", block_node)

    graph.add_edge(START, "understand")
    graph.add_edge("understand", "safety_input")
    graph.add_conditional_edges("safety_input", route_safety, {"pass": "make_plan", "blocked": "block"})
    graph.add_edge("make_plan", "run_agents")
    graph.add_edge("run_agents", "compose")
    graph.add_edge("compose", "safety_output")
    graph.add_conditional_edges("safety_output", route_safety, {"pass": "finalize", "blocked": "block"})
    graph.add_edge("finalize", END)
    graph.add_edge("block", END)
    return graph.compile()
