"""Trace helpers. The trace is a list of small JSON-safe steps."""

from __future__ import annotations


def add(trace: list[dict], step: str, detail: dict | None = None) -> list[dict]:
    trace.append({"step": step, "detail": detail or {}})
    return trace


def agent(trace: list[dict], name: str, result) -> list[dict]:
    return add(
        trace,
        "agent",
        {
            "agent": name,
            "status": result.status,
            "facts": len(result.facts),
            "sources": len(result.sources),
            "depth": result.depth,
        },
    )


def hop(trace: list[dict], source: str, request, depth: int) -> list[dict]:
    return add(
        trace,
        "a2a",
        {
            "from": source,
            "to": request.to,
            "ask": request.ask,
            "args": request.args,
            "depth": depth,
        },
    )


def ignored(trace: list[dict], source: str, request, reason: str) -> list[dict]:
    return add(trace, "a2a_ignored", {"from": source, "to": request.to, "reason": reason})
