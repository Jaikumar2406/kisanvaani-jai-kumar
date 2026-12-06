"""P40: turn a photo diagnosis from the closed list into words the agents read.

The vision-service returns only a crop, a problem name from a fixed list and a
confidence. Here that choice becomes a fixed English description, written from
the pack's crop guides, in the same "[photo: ...]" form the eval uses (Q036).
Nothing the model writes reaches the agents, the farmer or the safety check.
"""

from __future__ import annotations

# Below this the farmer's words decide, as if there were no diagnosis.
MIN_CONFIDENCE = 0.70

DESCRIPTIONS = {
    ("soybean", "rust"): "soybean leaf with rust pustules (brown-red powdery spots under the leaf)",
    ("soybean", "yellow_mosaic"): "soybean leaves with yellow mosaic (yellow and green patches)",
    ("soybean", "girdle_beetle"): "soybean stem with girdle beetle or stem fly damage (ring cuts, wilting top)",
    ("cotton", "pink_bollworm"): "cotton bolls with pink bollworm (exit holes, pink larvae, rosette flowers)",
    ("cotton", "whitefly"): "cotton leaves with whitefly (tiny white insects, sticky leaves, sooty mould)",
    ("paddy", "blast"): "paddy leaf with blast (spindle-shaped spots, grey centres, brown edges)",
    ("paddy", "brown_planthopper"): "paddy plants with brown planthopper (brown insects at the base, hopper burn)",
    ("paddy", "sheath_blight"): "paddy leaf sheath with sheath blight (oval grey-green spots near the water)",
    ("onion", "thrips"): "onion leaves with thrips damage (silvery streaks)",
    ("onion", "purple_blotch"): "onion leaves with purple blotch spots",
}

# Names the farmer sees: the pack glossary's local word where it has one, else English.
LOCAL_NAMES = {
    "rust": {"en": "rust", "hi": "गेरुआ (rust)", "ta": "துரு நோய் (rust)"},
    "yellow_mosaic": {"en": "yellow mosaic", "hi": "पीला मोज़ेक (yellow mosaic)"},
    "girdle_beetle": {"en": "girdle beetle or stem fly", "hi": "चक्र भृंग / तना मक्खी"},
    "pink_bollworm": {"en": "pink bollworm", "hi": "गुलाबी सुंडी (pink bollworm)", "mr": "बोंड अळी (bollworm)",
                      "te": "గులాబీ రంగు పురుగు (pink bollworm)"},
    "whitefly": {"en": "whitefly", "hi": "सफ़ेद मक्खी (whitefly)", "te": "తెల్లదోమ (whitefly)"},
    "blast": {"en": "blast", "ta": "குலை நோய் (blast)"},
    "brown_planthopper": {"en": "brown planthopper", "ta": "புகையான் (brown planthopper)"},
    "sheath_blight": {"en": "sheath blight"},
    "thrips": {"en": "thrips", "mr": "फुलकिडे (thrips)"},
    "purple_blotch": {"en": "purple blotch", "mr": "करपा (purple blotch)"},
}


def problem_name(problem: str, language: str) -> str:
    names = LOCAL_NAMES.get(problem, {})
    return names.get(language) or names.get("en") or problem


def accepted(diagnosis: dict | None, crop_in_words: str | None) -> bool:
    """Use a diagnosis only when it is confident, about a crop photo, and agrees with the farmer."""

    if not diagnosis or diagnosis.get("status") != "ok" or not diagnosis.get("is_crop_photo"):
        return False
    if (diagnosis.get("crop"), diagnosis.get("problem")) not in DESCRIPTIONS:
        return False
    if float(diagnosis.get("confidence") or 0.0) < MIN_CONFIDENCE:
        return False
    # The farmer named a different crop: trust neither guess, let the words and an expert decide.
    return not crop_in_words or crop_in_words == diagnosis.get("crop")


def described(text: str, diagnosis: dict) -> str:
    """The farmer's words with the photo's description in front, as in eval row Q036."""

    description = DESCRIPTIONS[(diagnosis["crop"], diagnosis["problem"])]
    return f"[photo: {description}] {text}".strip()


def estimate_caveat(diagnosis: dict) -> str:
    # Matched by phrases._CAVEATS and shown because it mentions an expert.
    return f"photo estimate: {diagnosis['problem']}; an expert can confirm it"
