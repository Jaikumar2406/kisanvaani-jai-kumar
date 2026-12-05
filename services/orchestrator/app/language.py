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


def detect_language(text: str, hint: str | None, identity_language: str | None = None) -> str:
    if hint:
        return hint
    if DEVANAGARI.search(text):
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
