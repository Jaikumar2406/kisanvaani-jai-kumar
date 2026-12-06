"""Text helpers shared by the rules: normalisation, word matching, numbers."""

from __future__ import annotations

import re
import unicodedata

# Python's \w misses Indic vowel signs, so the Devanagari to Sinhala blocks count
# as word characters (same rule as the orchestrator).
WORD_CHARS = r"\w\u0900-\u0DFF"
_PATTERNS: dict[tuple[str, bool], re.Pattern] = {}
NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


def normalise(text: str) -> str:
    """NFC, lowercase, punctuation to spaces (keeps Indic letters and digits)."""

    text = unicodedata.normalize("NFC", text or "").lower()
    text = re.sub(rf"[^{WORD_CHARS}\s.%]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _pattern(word: str, whole: bool) -> re.Pattern:
    key = (word, whole)
    if key not in _PATTERNS:
        body = re.escape(normalise(word))
        tail = rf"(?![{WORD_CHARS}])" if whole else ""
        _PATTERNS[key] = re.compile(rf"(?<![{WORD_CHARS}]){body}{tail}")
    return _PATTERNS[key]


def has_any(text: str, words, whole: bool = False) -> bool:
    """True if any word starts a word in ``text`` (or matches whole words)."""

    normalised = normalise(text)
    return any(_pattern(word, whole).search(normalised) for word in words if word)


def find_all(text: str, words, whole: bool = True) -> list[str]:
    normalised = normalise(text)
    return [word for word in words if word and _pattern(word, whole).search(normalised)]


def canonical_number(raw: str) -> str:
    """46,200 -> 46200; 300.0 -> 300; 02 -> 2."""

    cleaned = raw.replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return cleaned
    return str(int(value)) if value.is_integer() else f"{value:g}"


def numbers_in(text) -> set[str]:
    # A fact value of 0 is falsy, so test for None, not truthiness.
    return {canonical_number(match) for match in NUMBER.findall("" if text is None else str(text))}


def sentences(text: str) -> list[str]:
    """Split on sentence ends (., ।, ?, !) and line breaks, keeping the delimiter."""

    parts = re.split(r"(?<=[.।?!])\s+|\n", text or "")
    return [part for part in parts if part.strip()]
