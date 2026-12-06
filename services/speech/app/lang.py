"""Which Deepgram language to request for a farmer's language (P37).

Measured on 5 Sarvam-spoken questions per language (character similarity to
the written question, 6 Dec 2026):

    hi  fixed 0.80  multi 0.89   fixed "hi" writes words like soybean and DAP in Latin
    mr  fixed 0.995 multi 0.99   multi labels Marathi as Hindi
    te  fixed 0.78  multi 0.97   fixed "te" cut sentences short
    ta  fixed 0.98  multi 0.98   multi once drifted into Kannada script
    en  fixed 0.98  multi 0.75   multi wrote Indian-accent English in Telugu script (M11, 5 clips)

So Hindi, Telugu and unknown speech use Deepgram's multilingual mode (it also
handles Hinglish), while Marathi, Tamil and English use their own model.
Recorded farmer voices may differ; re-measure with the M11 clips.
"""

from __future__ import annotations

FIXED_MODEL_LANGUAGES = {"mr", "ta", "en"}


def stt_request_language(language: str | None) -> str:
    """The Deepgram ``language`` parameter for the farmer's chosen or profile language."""

    value = (language or "").strip().lower()
    return value if value in FIXED_MODEL_LANGUAGES else "multi"
