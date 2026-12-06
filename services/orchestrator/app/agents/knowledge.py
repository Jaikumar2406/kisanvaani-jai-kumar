"""Knowledge agent: answer advisory questions from cited document excerpts."""

from __future__ import annotations

from common.models import Fact, Source

from ..state import AgentResult

HISTORY_WORDS = [
    "2025", "previous", "old", "earlier", "history", "superseded", "changed", "change",
    "पहले", "पुराना", "बदलाव", "इतिहास", "बदल", "जुना",
]

DOMAIN_WORDS = {
    "schemes": ["subsidy", "scheme", "सब्सिडी", "योजना", "अनुदान"],
    "finance": ["insurance", "claim", "loan", "kcc", "credit", "बीमा", "दावा", "ऋण", "कर्ज", "विमा"],
    "crop_health": ["pest", "disease", "spray", "dose", "fungus", "insect", "कीट", "रोग", "छिड़काव", "मात्रा", "दवा", "कीड", "फवारणी"],
    "supply_chain": ["order", "delivery", "storage", "depot", "stock", "ऑर्डर", "डिलीवरी", "भंडारण", "साठवण", "स्टॉक"],
    "inputs": ["pesticide safety", "protective", "safety", "सुरक्षा"],
}


def wants_history(text: str) -> bool:
    lowered = (text or "").lower()
    return any(word in lowered for word in HISTORY_WORDS)


def infer_domain(text: str) -> str | None:
    lowered = (text or "").lower()
    for domain, words in DOMAIN_WORDS.items():
        if any(word in lowered for word in words):
            return domain
    return None


def run_knowledge(
    knowledge_client,
    identity: dict,
    query: str,
    include_superseded: bool = False,
    commodity: str | None = None,
) -> AgentResult:
    if knowledge_client is None:
        return AgentResult(
            agent="knowledge",
            status="cannot_answer",
            caveats=["knowledge unavailable"],
            confidence=0.0,
        )

    domain = infer_domain(query)
    response = knowledge_client.search(
        query,
        k=3,
        include_superseded=include_superseded and identity.get("role") == "admin",
        domain=domain,
    )
    if response.get("status") != "ok":
        caveat = response.get("caveat") or "no_knowledge"
        return AgentResult(
            agent="knowledge",
            status="cannot_answer",
            caveats=[caveat],
            confidence=0.0,
        )

    results = response.get("results", [])
    if commodity and domain in ("crop_health", "inputs"):
        results = [
            result
            for result in results
            if not result.get("crop") or result.get("crop") == commodity
        ]
        if not results:
            return AgentResult(
                agent="knowledge",
                status="cannot_answer",
                caveats=["no_knowledge"],
                confidence=0.0,
            )

    year = next((token for token in query.split() if token.isdigit() and len(token) == 4), None)
    if year:
        results = sorted(
            results,
            key=lambda result: 0 if str(result.get("effective_from", "")).startswith(year) else 1,
        )

    facts: list[Fact] = []
    sources: list[Source] = []
    seen_docs: set[str] = set()
    limit = 3 if include_superseded else 1
    for result in results:
        if len(facts) >= limit:
            break
        doc_id = result.get("doc_id") or ""
        if doc_id in seen_docs:
            continue
        seen_docs.add(doc_id)
        index = len(facts)
        title = result.get("title") or "Document"
        if result.get("is_current") is False:
            title = f"{title} (superseded)"
        facts.append(
            Fact(
                key=f"knowledge_{index}",
                value=result.get("text", ""),
                source_ids=[index],
            )
        )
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

    best = float(response.get("best_score") or 0.0)
    return AgentResult(
        agent="knowledge",
        status="ok" if facts else "cannot_answer",
        facts=facts,
        sources=sources,
        confidence=min(max(best, 0.0), 1.0),
    )
