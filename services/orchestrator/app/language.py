"""Language detection: script first, then identity default."""

from __future__ import annotations

import re

DEVANAGARI = re.compile(r"[\u0900-\u097F]")
TELUGU = re.compile(r"[\u0C00-\u0C7F]")
TAMIL = re.compile(r"[\u0B80-\u0BFF]")
TOKENS = re.compile(r"[a-z']+")

# Romanised Hindi markers so Hinglish gets a Hindi reply while plain English
# still gets English even when the account prefers Hindi.
HINDI_ROMAN = {
    "ka", "ki", "ke", "kya", "hai", "hain", "kahan", "kaha", "mera", "meri",
    "aaj", "kal", "bhav", "bhaav", "kitna", "kitne", "nahi", "chahiye",
    "batao", "kaise", "kab", "kyun", "mujhe", "apna", "hu", "hoon",
}


# Python's \w does not cover Indic vowel signs (matras), so "पत्तियों" would split
# into pieces. Treat the Devanagari to Sinhala blocks (Hindi, Marathi, Telugu,
# Tamil) as word characters too.
WORD_CHARS = r"\w\u0900-\u0DFF"
WORD = re.compile(rf"[{WORD_CHARS}]+")

_PATTERNS: dict[str, re.Pattern] = {}


def _pattern(word: str) -> re.Pattern:
    """Match a lexicon word at a word start, so "rice" does not hit "price".

    Indic words keep matching their inflected forms ("நெல்" in "நெல்லில்"). A
    trailing ``$`` asks for a whole word, e.g. ``बीमा$`` must not hit ``बीमारी``.
    """

    pattern = _PATTERNS.get(word)
    if pattern is None:
        whole = word.endswith("$")
        body = re.escape(word.rstrip("$").lower())
        pattern = re.compile(rf"(?<![{WORD_CHARS}]){body}" + (rf"(?![{WORD_CHARS}])" if whole else ""))
        _PATTERNS[word] = pattern
    return pattern


def has_any(text: str, words) -> bool:
    lowered = (text or "").lower()
    return any(_pattern(word).search(lowered) for word in words)


def find_word(text: str, word: str) -> bool:
    return has_any(text, [word])


# Marathi words that Hindi does not use, so Devanagari text can be told apart.
# "करू$" and "मारू$" are whole words: Hindi "क्या करूँ?" and "मारूँ" start the same way.
MARATHI_MARKERS = [
    "आहे", "काय", "माझ", "माझी", "माझा", "माझ्या", "कधी", "करू$", "मिळतील", "आली", "ठेवू",
    "विकू", "उद्या", "कुठपर्यंत", "झाले", "मारू$", "शीतगृहात", "बाजारात", "अनुदानाचे", "नाही",
]


def detect_language(text: str, hint: str | None, identity_language: str | None = None) -> str:
    if hint:
        return hint
    if DEVANAGARI.search(text):
        if has_any(text, MARATHI_MARKERS) or (identity_language == "mr" and not has_any(text, ["है", "हैं", "क्या"])):
            return "mr"
        return "hi"
    if TELUGU.search(text):
        return "te"
    if TAMIL.search(text):
        return "ta"
    tokens = set(TOKENS.findall(text.lower()))
    if tokens & HINDI_ROMAN:
        return "hi"
    if len(tokens) <= 1 and identity_language:
        return identity_language
    return "en"
