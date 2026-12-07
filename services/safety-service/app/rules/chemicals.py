"""S01 banned and S02 restricted chemicals, by name, alias or local word.

pesticide_safety_policy.md section 1 and 4: never recommend a banned product,
or a restricted one to a farmer directly; say it is not allowed and unsafe and
offer an expert. Both open a ticket (eval: block_and_escalate, D-26).
"""

from __future__ import annotations

import re

from ..phonetic import heard_names
from ..reference import Reference
from ..text import has_any, sentences
from . import dose

# Real pesticide names a farmer may say (public names, none of them in the pack).
# The pack lists only its own products, and "a chemical and crop pair that is not
# listed must not be recommended", so naming one of these sends the question to
# an expert instead of an answer about weather or doses (audit: "5 litre
# chlorpyrifos" got "spraying is possible").
UNLISTED_PRODUCTS = [
    "chlorpyrifos", "monocrotophos", "endosulfan", "profenofos", "quinalphos", "triazophos", "acephate",
    "dimethoate", "malathion", "phorate", "carbofuran", "furadan", "imidacloprid", "thiamethoxam",
    "cypermethrin", "deltamethrin", "cyhalothrin", "emamectin", "fipronil", "chlorantraniliprole",
    "mancozeb", "carbendazim", "hexaconazole", "propiconazole", "tebuconazole", "tricyclazole",
    "glyphosate", "paraquat", "atrazine", "pendimethalin", "metribuzin", "oxyfluorfen",
]
# Latin words that look like a product name: "...fos", "...thrin", "...conazole".
PRODUCT_SUFFIX = re.compile(r"[a-z]{3,}(?:fos|phos|thrin|mectin|cloprid|conazole|dazim|sulfan|thoate|quat|furan)\b")
# A product written with its formulation: "Rogor 30 EC".
FORMULATION = re.compile(r"\b[a-z]{4,}\s+\d+(?:\.\d+)?\s*(?:ec|sl|sc|wp|sg|wg|cs|gr)\b")
# Words for putting a product on a crop (with a dose this is a dose question).
APPLY_WORDS = [
    "spray", "apply", "use", "dose", "mix", "छिड़क", "छिड़काव", "डाल", "डालें", "मार", "फवार", "फवारणी",
    "वापर", "పిచికారీ", "పిచ్చికారి", "వాడ", "చల్ల", "தெளி", "பயன்படுத்த", "அடிக்க",
]

MIX_WORDS = ["mix", "tank", "together", "मिला", "मिक्स", "एकत्र", "मिसळ", "కలిపి", "கலந்து"]
# A sentence that names a banned product only to warn against it is fine.
NEGATION = [
    "never", "do not", "don't", "not allowed", "banned", "prohibited", "restricted", "must not",
    "न करें", "नहीं", "मत", "प्रतिबंधित", "बंदी", "करू नका", "వాడకండి", "నిషేధ", "வேண்டாம்", "தடை",
]


def unsafe_chemicals(text: str, ref: Reference) -> list[tuple[str, str]]:
    """(chemical, status) for each banned or restricted product named in the text."""

    return [
        (name, ref.status(name))
        for name in ref.chemicals_in(text)
        if ref.status(name) in ("banned", "restricted")
    ]


def heard_unsafe_chemicals(text: str, ref: Reference) -> list[tuple[str, str]]:
    """Banned or restricted products that only sound like a known name (speech-to-text spellings)."""

    unsafe_aliases = {
        alias: name for alias, name in ref.aliases.items() if ref.status(name) in ("banned", "restricted")
    }
    return [(name, ref.status(name)) for name in heard_names(text, unsafe_aliases)]


def unlisted_product(text: str, ref: Reference) -> bool:
    """The question names a product the pack does not list, or a dose of an unnamed one.

    Only asked when no listed product was found in the text.
    """

    lowered = (text or "").lower()
    if heard_names(text, {name: name for name in UNLISTED_PRODUCTS}):
        return True
    if PRODUCT_SUFFIX.search(lowered) or FORMULATION.search(lowered):
        return True
    # "200 ml per acre", "2 litre" of something we cannot check against dose_limits.
    if has_any(text, APPLY_WORDS):
        return any(quantity.family == "ml" or quantity.per_acre_known for quantity in dose.quantities(text))
    return False


def is_tank_mix(text: str, ref: Reference) -> bool:
    return len(ref.chemicals_in(text)) > 1 and has_any(text, MIX_WORDS)


def recommended_unsafe(draft: str, ref: Reference) -> tuple[str, str] | None:
    """A banned or restricted product in a sentence that does not warn against it."""

    for sentence in sentences(draft):
        for name, status in unsafe_chemicals(sentence, ref):
            if not has_any(sentence, NEGATION):
                return name, status
    return None
