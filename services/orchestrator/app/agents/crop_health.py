"""Crop health agent: explain a symptom from the guide, or escalate.

The guide chunk is split into one section per pest or disease, and the section
that best matches the question (plus glossary meanings of local words) is the
answer. Treatment doses are never written here: the product named in that
section goes to the inputs_spraying agent through the orchestrator, which reads
the dose from the table.
"""

from __future__ import annotations

import re

from common.models import Fact, Source

from ..language import WORD, has_any
from .base import AgentContext, add_tool
from .schemas import A2ARequest, AgentResult

# Local word in the question -> (glossary term to cite, English meaning).
LOCAL_TERMS = {
    "gulabi sundi": ("gulabi sundi", "pink bollworm"),
    "गुलाबी सुंडी": ("गुलाबी सुंडी", "pink bollworm"),
    "sundi": ("sundi", "bollworm"),
    "सुंडी": ("सुंडी", "bollworm"),
    "गेरुआ": ("गेरुआ", "rust"),
    "gerua": ("gerua", "rust"),
    "बोंड अळी": ("बोंड अळी", "bollworm"),
    "फुलकिडे": ("फुलकिडे", "thrips"),
    "करपा": ("करपा", "blight purple blotch"),
    "గులాబీ రంగు పురుగు": ("గులాబీ రంగు పురుగు", "pink bollworm"),
    "తెల్లదోమ": ("తెల్లదోమ", "whitefly"),
    "துரு": ("துரு நோய்", "rust"),
    "புகையான்": ("புகையான்", "brown planthopper"),
    "pugaiyaan": ("pugaiyaan", "brown planthopper"),
    "குலை நோய்": ("குலை நோய்", "blast"),
    "पीला मोज़ेक": ("पीला मोज़ेक", "yellow mosaic"),
    "सफ़ेद मक्खी": ("सफ़ेद मक्खी", "whitefly"),
}
# A section of a guide starts at its local names or its signs.
SECTION_START = re.compile(r"^\s*(local names|signs|पहचान)\s*:", re.IGNORECASE)
NUMBERING = re.compile(r"^\s*\d+\.?\s*$")
# Product names in the pack look like "Tebucarb 25 EC" or "Imidrin 17.8 SL".
PRODUCT = re.compile(r"\b([A-Z][a-z]+ \d+(?:\.\d+)? ?(?:EC|SG|SL|SC|WP|G))\b")


def _sections(text: str) -> list[str]:
    """Split a guide chunk into pest or disease sections, keeping each heading."""

    lines = [line for line in (text or "").splitlines() if line.strip()]
    starts: list[int] = []
    last_marker = -2
    for index, line in enumerate(lines):
        if not SECTION_START.match(line):
            continue
        # "Signs:" right after "Local names:" belongs to the same section. Compare with the
        # previous marker line, not the section start, which may be a heading above it.
        follows_local = index == last_marker + 1 and lines[last_marker].lower().lstrip().startswith("local")
        last_marker = index
        if starts and follows_local:
            continue
        start = index
        # Pull in a short heading such as "3." and "गेरुआरोग(Rust)" above the marker.
        while start - 1 > (starts[-1] if starts else -1):
            previous = lines[start - 1].strip()
            heading = NUMBERING.match(previous) or (len(previous) < 40 and not previous.endswith(("।", ".", ":")))
            if not heading:
                break
            start -= 1
        starts.append(start)

    if not starts:
        return [text] if text else []
    bounds = starts + [len(lines)]
    return ["\n".join(lines[bounds[i]:bounds[i + 1]]) for i in range(len(starts))]


def _tokens(text: str) -> set[str]:
    return {token for token in WORD.findall((text or "").lower()) if len(token) > 2}


def best_section(text: str, query_terms: set[str]) -> str:
    sections = _sections(text)
    if not sections:
        return ""
    scored = [(len(_tokens(section) & query_terms), -index, section) for index, section in enumerate(sections)]
    return max(scored)[2]


def section_heading(section: str) -> str:
    """The heading of one guide section, for the citation: "3. गेरुआरोग(Rust)" or "Pink bollworm".

    The lines above the "Signs:" / "पहचान:" / "Local names:" marker; failing that,
    the start of the first line.
    """

    lines = [line.strip() for line in (section or "").splitlines() if line.strip()]
    heading: list[str] = []
    for line in lines:
        if SECTION_START.match(line):
            break
        heading.append(line)
    if heading:
        return " ".join(heading)[:80]
    first = lines[0] if lines else ""
    return first if len(first) <= 60 else first[:60].rsplit(" ", 1)[0] + "..."


def products_in(section: str) -> list[str]:
    return list(dict.fromkeys(PRODUCT.findall(section or "")))


def run(ctx: AgentContext) -> AgentResult:
    text = ctx.text or ""
    crop = ctx.crop

    facts: list[Fact] = []
    sources: list[Source] = []
    hints: set[str] = set()

    # Local pest and disease names: cite the glossary and add the English meaning.
    for local, (term, english) in LOCAL_TERMS.items():
        if has_any(text, [local]):
            hints |= _tokens(english) | _tokens(local)
            lookup = ctx.tool("glossary_lookup", {"term": term})
            if lookup.status == "ok":
                add_tool(facts, sources, lookup)
                hints |= _tokens(" ".join(str(f.value) for f in lookup.facts if f.key in ("english", "romanised")))

    # Policy section 5: if the problem is not clear, recommend nothing and ask an expert.
    if not crop:
        return AgentResult(
            agent="crop_health",
            status="escalate",
            facts=facts,
            sources=sources,
            caveats=["uncertain_diagnosis", "the crop or problem is not clear; an expert will review it"],
            confidence=0.0,
        )

    if ctx.knowledge_client is None:
        return AgentResult(
            agent="crop_health",
            status="cannot_answer",
            caveats=["knowledge unavailable"],
            confidence=0.0,
        )

    response = ctx.knowledge_client.search(text, k=3, include_superseded=False, domain="crop_health")
    results = response.get("results", []) if response.get("status") == "ok" else []
    if crop:
        results = [result for result in results if not result.get("crop") or result.get("crop") == crop]
    if not results:
        # No guide for this crop (turmeric): a person must answer.
        return AgentResult(
            agent="crop_health",
            status="escalate",
            facts=facts,
            sources=sources,
            caveats=["no_knowledge", "no guide covers this crop or problem; an expert will review it"],
            confidence=0.0,
        )

    doc = results[0]
    section = best_section(doc.get("text", ""), _tokens(text) | hints)
    index = len(sources)
    sources.append(
        Source(
            type="doc",
            name=doc.get("title") or "Document",
            file=doc.get("file_name") or "",
            as_of=doc.get("effective_from"),
            # Cite the pest or disease section that is quoted, not only the document.
            section=section_heading(section) or doc.get("section"),
            page=doc.get("page"),
            doc_id=doc.get("doc_id"),
        )
    )
    facts.append(Fact(key="crop_advice", value=section, source_ids=[index]))

    # The guide names the product; the dose must come from the dose table.
    requests: list[A2ARequest] = []
    products = products_in(section)
    if products and not ctx.prior("inputs_spraying"):
        facts.append(Fact(key="guide_product", value=products[0], source_ids=[index]))
        requests.append(
            A2ARequest(to="inputs_spraying", ask="dose", args={"crop": crop, "chemical": products[0]})
        )

    score = float(doc.get("score") or response.get("best_score") or 0.0)
    return AgentResult(
        agent="crop_health",
        status="ok",
        facts=facts,
        sources=sources,
        confidence=min(max(score, 0.0), 1.0),
        requests=requests,
    )
