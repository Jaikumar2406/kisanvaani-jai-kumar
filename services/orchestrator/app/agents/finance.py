"""Finance agent: the farmer's own loans, ledger, claims and subsidies.

Money numbers come from the finance tools. Documents only explain what a number
means; the agent never gives loan or investment advice.
"""

from __future__ import annotations

from common.models import Fact, Source

from ..language import has_any
from .base import AgentContext, result_from_tool
from .schemas import A2ARequest, AgentResult

ADVICE_WORDS = [
    "waive", "should i take", "should i borrow", "take the loan", "take a loan",
    "ले लूँ", "ले लूं", "साहूकार", "सलाह", "waived", "invest",
]
CLAIM_WORDS = ["claim", "insurance", "दावा", "दाव", "बीमा$", "बीमे", "क्लेम", "विम", "క్లెయిమ్", "బీమా", "காப்பீ"]
LEDGER_WORDS = [
    "ledger", "account", "balance", "credit", "member credit", "खाते", "खाता", "बैलेंस",
    "पैसा", "पैसे", "सोसाइटी", "खातं", "ఖాతా", "கணக்கு",
]
SUBSIDY_WORDS = ["subsidy", "सब्सिडी", "अनुदान", "సబ్సిడీ", "மானியம்"]
LOAN_WORDS = [
    "loan", "kcc", "overdue", "installment", "instalment", "due", "interest", "repayment",
    "कर्ज़", "कर्ज", "लोन", "ऋण", "किस्त", "बकाया", "ब्याज", "रुण", "हप्ता", "రుణం", "వాయిదా",
    "கடன்", "தவணை",
]


def _append_knowledge(ctx: AgentContext, facts: list[Fact], sources: list[Source], domain: str) -> None:
    if ctx.knowledge_client is None:
        return
    response = ctx.knowledge_client.search(ctx.text, k=1, include_superseded=False, domain=domain)
    if response.get("status") != "ok" or not response.get("results"):
        return
    result = response["results"][0]
    index = len(sources)
    sources.append(
        Source(
            type="doc",
            name=result.get("title") or "Document",
            file=result.get("file_name") or "",
            as_of=result.get("effective_from"),
            section=result.get("section"),
            page=result.get("page"),
            doc_id=result.get("doc_id"),
        )
    )
    facts.append(Fact(key="explanation", value=result.get("text", ""), source_ids=[index]))


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""

    # Asked by the market agent (sell or store): only the next loan due date.
    if ctx.ask == "loan_due":
        if ctx.role != "farmer":
            return AgentResult(agent="finance", status="cannot_answer", confidence=0.3)
        return result_from_tool("finance", ctx.tool("get_my_loans", {}))

    if has_any(text, ADVICE_WORDS):
        return AgentResult(
            agent="finance",
            status="escalate",
            caveats=["the assistant cannot give loan advice or change loan terms; please talk to your field officer"],
            confidence=0.4,
        )

    # A field officer may ask about a farmer by id; row-level security returns
    # rows only for farmers in the officer's district (else safety refuses, S14).
    if ctx.role == "field_officer" and ctx.slots.get("farmer_id"):
        tool_result = ctx.tool("get_farmer_loans", {"farmer_id": ctx.slots["farmer_id"]})
        if tool_result.status != "ok":
            return AgentResult(agent="finance", status="cannot_answer", confidence=0.3)
        return result_from_tool("finance", tool_result)

    if ctx.role != "farmer":
        return AgentResult(
            agent="finance",
            status="cannot_answer",
            caveats=["own-finance view is available to farmers in this build"],
            confidence=0.3,
        )

    requests: list[A2ARequest] = []
    if has_any(text, SUBSIDY_WORDS) and not ctx.prior("schemes"):
        requests.append(A2ARequest(to="schemes", ask="subsidy_status", args={}))

    if has_any(text, CLAIM_WORDS):
        tool_result = ctx.tool("get_my_claims", {})
        domain = "finance"
    elif has_any(text, LEDGER_WORDS):
        args = {"days": 30} if has_any(text, ["month", "महीने", "महिना"]) else {}
        tool_result = ctx.tool("get_my_ledger", args)
        domain = "finance"
    elif has_any(text, SUBSIDY_WORDS):
        tool_result = ctx.tool("get_my_subsidies", {})
        domain = "schemes"
    elif has_any(text, LOAN_WORDS):
        tool_result = ctx.tool("get_my_loans", {})
        domain = "finance"
    else:
        tool_result = ctx.tool("get_my_loans", {})
        domain = "finance"

    facts = list(tool_result.facts)
    sources = list(tool_result.sources)
    if tool_result.status == "ok":
        _append_knowledge(ctx, facts, sources, domain)

    return AgentResult(
        agent="finance",
        status="ok" if tool_result.status == "ok" else "cannot_answer",
        facts=facts,
        sources=sources,
        caveats=list(tool_result.caveats),
        confidence=0.8 if tool_result.caveats else 1.0,
        requests=requests,
    )
