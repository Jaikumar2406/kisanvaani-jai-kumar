"""Schemes agent: current official documents plus the farmer's own applications."""

from __future__ import annotations

import re

from common.models import Fact, Source

from ..language import has_any
from .base import AgentContext, add_tool
from .schemas import AgentResult

SCHEME_TABLE_WORDS = ["scheme", "schemes", "yojana", "योजना", "list", "सूची"]
SUBSIDY_WORDS = ["subsidy", "सब्सिडी", "अनुदान", "సబ్సిడీ", "மானியம்"]
APPLICATION_WORDS = [
    "application", "apply", "status", "दरखास्त", "दरख़ास्त", "आवेदन", "स्थिति", "దరఖాస్తు", "விண்ணப்பம்",
]

PERCENT = re.compile(r"(\d{1,2})\s*(?:percent|%)", re.IGNORECASE)
CAP = re.compile(r"(?:Rs\.?|₹)\s*([\d,]+)\s*(?:per acre|/acre)", re.IGNORECASE)


def _derive_amount(text: str, acres: float | None) -> list[Fact]:
    """Derive a total in code from numbers found in the cited document."""

    if not acres:
        return []
    percent = PERCENT.search(text)
    cap = CAP.search(text)
    if not percent or not cap:
        return []
    rate = int(percent.group(1))
    cap_rs = int(cap.group(1).replace(",", ""))
    amount = round(acres * cap_rs * rate / 100)
    return [
        Fact(key="acres", value=acres, unit="acres"),
        Fact(key="subsidy_percent", value=rate, unit="%"),
        Fact(key="subsidy_cap_rs_per_acre", value=cap_rs, unit="Rs/acre"),
        Fact(key="estimated_subsidy_rs", value=amount, unit="Rs"),
    ]


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""
    facts: list[Fact] = []
    sources: list[Source] = []
    caveats: list[str] = []
    status = "ok"

    if has_any(text, SCHEME_TABLE_WORDS):
        table = ctx.tool("get_schemes", {})
        facts.extend(table.facts)
        sources.extend(table.sources)
        caveats.extend(table.caveats)
        if table.status != "ok":
            status = "cannot_answer"

    # A finance agent asking for subsidy status also means the farmer's own rows.
    wants_own = ctx.ask == "subsidy_status" or has_any(text, SUBSIDY_WORDS + APPLICATION_WORDS)
    if wants_own:
        if ctx.role == "farmer":
            own = ctx.tool("get_my_subsidies", {})
            add_tool(facts, sources, own)
            if own.status != "empty":
                caveats.extend(own.caveats)
            if own.status not in ("ok", "empty"):
                status = "cannot_answer"
        else:
            caveats.append("own-subsidy view is available to farmers in this build")
            status = "cannot_answer"

    doc_facts: list[Fact] = []
    if ctx.knowledge_client is not None:
        response = ctx.knowledge_client.search(
            ctx.text, k=3, include_superseded=False, domain="schemes"
        )
        if response.get("status") == "ok":
            for result in response.get("results", [])[:1]:
                index = len(sources)
                title = result.get("title") or "Document"
                if result.get("is_current") is False:
                    title = f"{title} (superseded)"
                sources.append(
                    Source(
                        type="doc",
                        name=title,
                        file=result.get("file_name") or "",
                        as_of=result.get("effective_from"),
                        section=result.get("section"),
                        page=result.get("page"),
                        doc_id=result.get("doc_id"),
                    )
                )
                doc_facts.append(
                    Fact(
                        key="scheme_document",
                        value=result.get("text", ""),
                        source_ids=[index],
                    )
                )
                for fact in _derive_amount(result.get("text", ""), ctx.slots.get("acres")):
                    doc_facts.append(fact.model_copy(update={"source_ids": [index]}))
        elif response.get("status") == "no_knowledge":
            caveats.append("no_knowledge")
            if not facts:
                status = "cannot_answer"
    facts.extend(doc_facts)

    if not facts and status == "ok":
        return AgentResult(
            agent="schemes",
            status="needs_info",
            missing=["scheme or crop"],
            confidence=0.4,
        )

    return AgentResult(
        agent="schemes",
        status=status,
        facts=facts,
        sources=sources,
        caveats=list(dict.fromkeys(caveats)),
        confidence=0.8 if caveats else 0.9,
    )
