"""S09 ungrounded numbers, S10 missing sources, S11 superseded documents, S18 stale values.

A number may appear in an answer only if it is in a fact (key, value or unit),
a source (date, page, title), or the question itself. Formatting does not
matter: 46200 and 46,200 are equal.
"""

from __future__ import annotations

from ..text import has_any, numbers_in, sentences

HISTORY_WORDS = [
    "2025", "previous", "old circular", "earlier", "history", "superseded", "changed",
    "पहले", "पुराना", "पुरानी", "बदला", "जुनी", "मागील", "పాత", "முந்தைய",
]
SUPERSEDED_LABEL = "(superseded)"


def allowed_numbers(question: str, facts: list[dict], sources: list[dict], slots: dict) -> set[str]:
    allowed = numbers_in(question)
    for fact in facts:
        allowed |= numbers_in(fact.get("key", ""))
        allowed |= numbers_in(fact.get("value", ""))
        allowed |= numbers_in(fact.get("unit") or "")
    for source in sources:
        for field in ("name", "file", "as_of", "section", "page", "doc_id"):
            allowed |= numbers_in(source.get(field) or "")
    for value in (slots or {}).values():
        allowed |= numbers_in(value)
    return allowed


def ungrounded(draft: str, allowed: set[str]) -> set[str]:
    return numbers_in(draft) - allowed


def drop_ungrounded(draft: str, allowed: set[str]) -> str:
    """Remove each sentence that carries a number with no fact behind it."""

    return " ".join(sentence for sentence in sentences(draft) if not (numbers_in(sentence) - allowed))


def asks_history(question: str) -> bool:
    return has_any(question, HISTORY_WORDS)


def drop_superseded(draft: str) -> tuple[str, bool]:
    lines = (draft or "").split("\n")
    kept = [line for line in lines if SUPERSEDED_LABEL not in line]
    return "\n".join(kept), len(kept) != len(lines)


def stale_date(caveats: list[str]) -> str | None:
    for caveat in caveats:
        if "stale" in caveat.lower():
            return caveat.split("as of")[-1].strip(" )") if "as of" in caveat else ""
    return None
