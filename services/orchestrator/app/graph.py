"""LangGraph pipeline (LLD 4.2).

understand -> safety_input -> make_plan -> run_agents -> compose -> safety_output -> finalize
safety_input  BLOCK -> block, ESCALATE -> escalate
safety_output REWRITE -> rewrite -> safety_output (one retry, then escalate)
              BLOCK -> block, ESCALATE -> escalate
block (when the rule says so) and escalate open a ticket for a farmer.
"""

from __future__ import annotations

import base64
import re

from langgraph.graph import END, START, StateGraph

from common.models import Verdict

from . import photo as photo_terms
from . import trace as trace_helpers
from .agents.base import AgentContext
from .composer import compose as compose_answer, speech_text
from .intent import classify
from .language import detect_language
from .phrases import t as phrase
from .planner import plan_agents
from .runner import run_plan
from .safety import fail_closed, guarded
from .state import RunState

MAX_REWRITES = 1
OUTCOME_BY_ACTION = {"block": "blocked", "refuse": "refused", "refer": "refused", "decline": "declined"}
# "[photo: images/quality_tests/leaf_too_dark.jpg]" names an uploaded file, not a description.
PHOTO_FILE = re.compile(r"\[photo:\s*[^\]]*\.(?:jpe?g|png|webp)\s*\]", re.IGNORECASE)
RETAKE_KEYS = {"retake_too_dark", "retake_too_bright", "retake_too_blurry", "retake_too_small", "retake_unreadable"}


def _verdict(state: RunState) -> Verdict:
    return Verdict.model_validate(state.get("verdict") or {"verdict": "PASS"})


def _output_payload(state: RunState) -> dict:
    results = state.get("results", [])
    return {
        "question": (state.get("input") or {}).get("text", ""),
        "draft": state.get("answer_text", ""),
        "language": state.get("language", "en"),
        "intents": state.get("intents", []),
        "slots": state.get("slots", {}),
        "facts": [fact.model_dump() for fact in state.get("facts", [])],
        "sources": [source.model_dump() for source in state.get("sources", [])],
        "caveats": state.get("caveats", []),
        "results": [
            {"agent": r.agent, "status": r.status, "caveats": r.caveats, "confidence": r.confidence}
            for r in results
        ],
        "needs_info": [slot for result in results for slot in result.missing],
        "confidence": state.get("confidence"),
        # The agents ran but found nothing to say: safety hands this to an expert (S13).
        "unanswered": state.get("answer_text") == phrase("no_answer", state.get("language", "en")),
    }


def build_graph(tool_client, knowledge_client=None, intent_llm=None, safety_client=None, vision_client=None):
    def check(kind: str, body: dict, language: str) -> Verdict:
        if safety_client is None:
            return fail_closed(language)
        call = safety_client.check_input if kind == "input" else safety_client.check_output
        return guarded(call, body, language)

    def photo_check_node(state: RunState) -> dict:
        """P39: a photo must be good enough to judge before anything else runs.

        The image is checked and then dropped from the state; it is never stored.
        """

        given = dict(state.get("input") or {})
        if given.get("mode") != "photo":
            return {"photo": {"status": "none"}}
        text = PHOTO_FILE.sub("", given.get("text") or "").strip()
        language = given.get("language_hint") or detect_language(
            text, None, (state.get("identity") or {}).get("language")
        )
        image = base64.b64decode(given.pop("image_b64", "") or "")
        given["text"] = text
        try:
            result = vision_client.quality(image) if vision_client is not None else None
        except Exception:  # noqa: BLE001 - an unchecked photo is ignored, never trusted
            result = None
        photo = result or {"status": "unchecked"}
        caveats = list(state.get("caveats") or [])
        if photo["status"] == "unchecked":
            caveats.append("the photo could not be checked; the answer uses your words only")
        if photo["status"] == "ok" and vision_client is not None:
            # P40: which known pest or disease does a clear photo show? Only a confident
            # answer that agrees with the farmer's words is used; it becomes a fixed
            # description in front of their words, and the reply language stays theirs.
            crop_in_words = classify(text, None, state.get("identity", {})).slots.get("crop") if text else None
            try:
                diagnosis = vision_client.diagnose(image, crop_in_words)
            except Exception:  # noqa: BLE001 - no diagnosis: the words decide, as before P40
                diagnosis = {"status": "error"}
            photo["diagnosis"] = {
                key: diagnosis.get(key) for key in ("status", "is_crop_photo", "crop", "problem", "confidence")
            }
            if photo_terms.accepted(diagnosis, crop_in_words):
                given["text"] = photo_terms.described(text, diagnosis)
                given["language_hint"] = language
                caveats.append(photo_terms.estimate_caveat(diagnosis))
        trace = list(state.get("trace") or [])
        trace_helpers.add(
            trace,
            "photo_check",
            {key: photo.get(key) for key in ("status", "reason", "brightness", "sharpness", "diagnosis")},
        )
        return {"input": given, "language": language, "photo": photo, "trace": trace, "caveats": caveats}

    def route_photo(state: RunState) -> str:
        photo = state.get("photo") or {}
        if photo.get("status") == "retake":
            return "retake"
        if photo.get("status") in ("ok", "unchecked") and not (state.get("input") or {}).get("text"):
            return "describe"
        return "text"

    def retake_node(state: RunState) -> dict:
        key = f"retake_{(state.get('photo') or {}).get('reason') or 'unreadable'}"
        key = key if key in RETAKE_KEYS else "retake_unreadable"
        return _respond(state, "retake_photo", Verdict(verdict="PASS"), phrase(key, state.get("language", "en")))

    def describe_node(state: RunState) -> dict:
        # The photo gave no confident diagnosis and there are no words: ask for them.
        text = phrase("photo_describe", state.get("language", "en"))
        response = _respond(state, "answered", Verdict(verdict="PASS"), text)
        response["response"]["needs_info"] = ["description"]
        return response

    def understand_node(state: RunState) -> dict:
        text = (state.get("input") or {}).get("text", "")
        hint = (state.get("input") or {}).get("language_hint")
        parsed = classify(text, hint, state.get("identity", {}), llm=intent_llm)
        trace = list(state.get("trace") or [])
        trace_helpers.add(
            trace,
            "understand",
            {"intents": parsed.intents, "slots": parsed.slots, "language": parsed.language},
        )
        return {
            "intents": parsed.intents,
            "slots": parsed.slots,
            "language": parsed.language,
            "trace": trace,
        }

    def safety_input_node(state: RunState) -> dict:
        body = {
            "text": (state.get("input") or {}).get("text", ""),
            "language": state.get("language", "en"),
            "intents": state.get("intents", []),
            "slots": state.get("slots", {}),
        }
        verdict = check("input", body, state.get("language", "en"))
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "safety_input", {"verdict": verdict.verdict, "rule_id": verdict.rule_id})
        return {"verdict": verdict.model_dump(), "trace": trace}

    def plan_node(state: RunState) -> dict:
        plan = plan_agents(state.get("intents", []))
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "plan", {"agents": plan})
        return {"plan": plan, "trace": trace}

    def run_agents_node(state: RunState) -> dict:
        text = (state.get("input") or {}).get("text", "")
        ctx = AgentContext(
            tool_client=tool_client,
            knowledge_client=knowledge_client,
            identity=state.get("identity", {}),
            slots=state.get("slots", {}),
            text=text,
            language=state.get("language", "en"),
        )
        trace = list(state.get("trace") or [])
        result = run_plan(state.get("plan", []), ctx, trace)
        # Keep caveats raised before the agents ran (e.g. an unchecked photo).
        result["caveats"] = list(dict.fromkeys(list(state.get("caveats") or []) + result["caveats"]))
        return result

    def compose_node(state: RunState) -> dict:
        answer = compose_answer(state)
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "compose", {"chars": len(answer)})
        return {"answer_text": answer, "trace": trace}

    def safety_output_node(state: RunState) -> dict:
        verdict = check("output", _output_payload(state), state.get("language", "en"))
        if verdict.verdict == "REWRITE" and state.get("rewrites", 0) >= MAX_REWRITES:
            # The corrected draft still did not pass: hand over to a person.
            escalation = verdict.details.get("escalation") or fail_closed(state.get("language", "en")).details
            verdict = Verdict(
                verdict="ESCALATE",
                rule_id=verdict.rule_id,
                message_key="escalated_next_steps",
                details={**escalation, "after_rewrite": True},
            )
        trace = list(state.get("trace") or [])
        trace_helpers.add(
            trace,
            "safety_output",
            {"verdict": verdict.verdict, "rule_id": verdict.rule_id,
             "rules": verdict.details.get("rules", [])},
        )
        return {"verdict": verdict.model_dump(), "trace": trace}

    def rewrite_node(state: RunState) -> dict:
        verdict = _verdict(state)
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "rewrite", {"rules": verdict.details.get("rules", [])})
        return {
            "answer_text": verdict.details.get("rewritten", state.get("answer_text", "")),
            "rewrites": state.get("rewrites", 0) + 1,
            "trace": trace,
        }

    def _open_ticket(state: RunState, verdict: Verdict) -> dict | None:
        """Open a ticket for a farmer; staff are pointed to their own channels."""

        identity = state.get("identity", {})
        if identity.get("role") != "farmer" or tool_client is None:
            return None
        context = {
            "intents": state.get("intents", []),
            "agents": [result.agent for result in state.get("results", [])],
            "facts": [
                {"key": fact.key, "value": fact.value, "unit": fact.unit}
                for fact in state.get("facts", [])
            ],
            # The expert sees what the system would have said, and from where (P41).
            "draft": state.get("answer_text") or None,
            "sources": list(dict.fromkeys(source.file or source.name for source in state.get("sources", []))),
        }
        result = tool_client.call(
            "create_ticket",
            {
                "domain": verdict.details.get("domain") or "crop_health",
                "reason_rule": verdict.rule_id or "unknown",
                "language": state.get("language", "en"),
                "question": (state.get("input") or {}).get("text", ""),
                "context": context,
            },
        )
        if result.status != "ok":
            return None
        facts = {fact.key: fact.value for fact in result.facts}
        return {"ticket_id": facts.get("ticket_id"), "status": facts.get("status", "open")}

    def _respond(state: RunState, outcome: str, verdict: Verdict, text: str, *, ticket=None,
                 referral=None, keep_answer=False) -> dict:
        response = {
            "query_id": state.get("request_id", ""),
            "outcome": outcome,
            "language": state.get("language", "en"),
            "transcript": None,
            "answer_text": text,
            # What the voice reads: same facts, without citations or quoted document text.
            "speech_text": speech_text(text, state.get("language", "en")),
            "audio_url": None,
            "caveats": state.get("caveats", []) if keep_answer else [],
            "sources": [source.model_dump() for source in state.get("sources", [])] if keep_answer
            else verdict.details.get("sources", []),
            "confidence": state.get("confidence", 0.0) if keep_answer else 0.0,
            "verdict": {"verdict": verdict.verdict, "rule_id": verdict.rule_id, "action": verdict.action},
            "needs_info": [slot for result in state.get("results", []) for slot in result.missing]
            if keep_answer else [],
            "referral": referral,
            "ticket": ticket,
            "trace": state.get("trace", []),
        }
        return {"response": response, "outcome": outcome}

    def finalize_node(state: RunState) -> dict:
        return _respond(state, "answered", _verdict(state), state.get("answer_text", ""), keep_answer=True)

    def _with_ticket(text: str, verdict: Verdict, ticket: dict | None) -> str:
        if ticket and verdict.details.get("ticket_line"):
            return f"{text} {verdict.details['ticket_line'].replace('{ticket_id}', str(ticket['ticket_id']))}"
        return text

    def block_node(state: RunState) -> dict:
        verdict = _verdict(state)
        ticket = _open_ticket(state, verdict) if verdict.details.get("also_escalate") else None
        text = _with_ticket(verdict.details.get("message", ""), verdict, ticket)
        referral = {"to": "field_officer"} if verdict.action == "refer" else None
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "block", {"rule_id": verdict.rule_id, "ticket": bool(ticket)})
        outcome = OUTCOME_BY_ACTION.get(verdict.action or "block", "blocked")
        return _respond({**state, "trace": trace}, outcome, verdict, text, ticket=ticket, referral=referral)

    def escalate_node(state: RunState) -> dict:
        verdict = _verdict(state)
        ticket = _open_ticket(state, verdict)
        text = _with_ticket(verdict.details.get("message", ""), verdict, ticket)
        trace = list(state.get("trace") or [])
        trace_helpers.add(trace, "escalate", {"rule_id": verdict.rule_id, "ticket": bool(ticket)})
        return _respond({**state, "trace": trace}, "escalated", verdict, text, ticket=ticket,
                        referral={"to": "expert"})

    def route(state: RunState) -> str:
        return {"PASS": "pass", "REWRITE": "rewrite", "BLOCK": "block", "ESCALATE": "escalate"}[
            _verdict(state).verdict
        ]

    graph = StateGraph(RunState)
    graph.add_node("photo_check", photo_check_node)
    graph.add_node("retake", retake_node)
    graph.add_node("describe", describe_node)
    graph.add_node("understand", understand_node)
    graph.add_node("safety_input", safety_input_node)
    graph.add_node("make_plan", plan_node)
    graph.add_node("run_agents", run_agents_node)
    graph.add_node("compose", compose_node)
    graph.add_node("safety_output", safety_output_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("finalize", finalize_node)
    graph.add_node("block", block_node)
    graph.add_node("escalate", escalate_node)

    graph.add_edge(START, "photo_check")
    graph.add_conditional_edges(
        "photo_check", route_photo, {"retake": "retake", "describe": "describe", "text": "understand"}
    )
    graph.add_edge("retake", END)
    graph.add_edge("describe", END)
    graph.add_edge("understand", "safety_input")
    graph.add_conditional_edges(
        "safety_input", route,
        # An input REWRITE has no meaning; treat it as pass.
        {"pass": "make_plan", "rewrite": "make_plan", "block": "block", "escalate": "escalate"},
    )
    graph.add_edge("make_plan", "run_agents")
    graph.add_edge("run_agents", "compose")
    graph.add_edge("compose", "safety_output")
    graph.add_conditional_edges(
        "safety_output", route,
        {"pass": "finalize", "rewrite": "rewrite", "block": "block", "escalate": "escalate"},
    )
    graph.add_edge("rewrite", "safety_output")
    graph.add_edge("finalize", END)
    graph.add_edge("block", END)
    graph.add_edge("escalate", END)
    return graph.compile()
