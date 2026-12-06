"""Rule-based understanding (template mode). Gemini JSON replaces this later.

Macro-areas are matched in code so the pipeline works with no API key. Slots
are only what we can see in the text plus the caller's own district.
"""

from __future__ import annotations

from .language import detect_language

MARKET_WORDS = [
    "price", "rate", "mandi", "market", "modal", "msp", "procurement",
    "भाव", "दाम", "कीमत", "बाजार", "मंडी", "किंमत", "ధర", "మార్కెట్", "விலை", "சந்தை",
]
SUPPLY_WORDS = [
    "order", "orders", "delivery", "status", "stock", "depot", "booking", "cold storage",
    "ऑर्डर", "डिलीवरी", "स्टॉक", "डिपो", "స్టాక్", "ఆర్డర్", "డెలివరీ", "ஆர்டர்", "இருப்பு", "கிடங்கு",
]
KNOWLEDGE_WORDS = [
    "pest", "pests", "disease", "diseases", "spray", "dose", "dosage", "fungus", "insect",
    "subsidy", "scheme", "schemes", "insurance", "claim", "claims", "loan", "kcc",
    "storage", "store", "sowing", "seed rate", "fertiliser", "fertilizer", "irrigation",
    "safety", "guideline", "guide", "policy", "eligibility", "documents", "apply",
    "कीट", "रोग", "छिड़काव", "मात्रा", "दवा", "सब्सिडी", "योजना", "बीमा", "दावा",
    "ऋण", "कर्ज", "भंडारण", "बुवाई", "खाद", "सिंचाई", "सुरक्षा", "दिशानिर्देश",
    "कीड", "रोग", "फवारणी", "प्रमाण", "विमा", "अर्ज", "साठवण", "पेरणी", "खत",
]

COMMODITIES = {
    "soybean": ["soybean", "soya", "सोयाबीन"],
    "wheat": ["wheat", "गेहूं", "गहू", "గోధుమ", "கோதுமை"],
    "gram": ["gram", "chana", "चना", "हरभरा"],
    "onion": ["onion", "प्याज", "कांदा", "ఉల్లిపాయ", "வெங்காயம்"],
    "cotton": ["cotton", "कपास", "कापूस", "పత్తి", "பருத்தி"],
    "chilli": ["chilli", "chili", "मिर्च", "मिरची", "మిరప", "மிளகாய்"],
    "paddy": ["paddy", "धान", "भात", "వరి", "நெல்"],
    "turmeric": ["turmeric", "हल्दी", "हळद", "పసుపు", "மஞ்சள்"],
    "groundnut": ["groundnut", "peanut", "मूंगफली", "शेंगदाणा", "వేరుశనగ", "நிலக்கடலை"],
}

DISTRICTS = {
    "Indore": ["indore", "इंदौर"],
    "Ujjain": ["ujjain", "उज्जैन"],
    "Nashik": ["nashik", "nasik", "नाशिक"],
    "Erode": ["erode", "ईरोड"],
    "Thanjavur": ["thanjavur", "tanjore", "तंजावुर"],
    "Warangal": ["warangal", "वरंगल"],
    "Nalgonda": ["nalgonda", "नलगोंडा"],
    "Jalgaon": ["jalgaon", "जलगांव"],
    "Lasalgaon": ["lasalgaon", "लासलगांव"],
}


def _first_match(text: str, lexicon: dict[str, list[str]]) -> str | None:
    lowered = text.lower()
    for canonical, words in lexicon.items():
        if any(word.lower() in lowered for word in words):
            return canonical
    return None


def understand(text: str, language_hint: str | None, identity: dict) -> dict:
    language = detect_language(text, language_hint, identity.get("language"))
    lowered = text.lower()

    intents: list[str] = []
    has_market = any(word in lowered for word in MARKET_WORDS)
    has_supply = any(word in lowered for word in SUPPLY_WORDS)
    has_knowledge = any(word in lowered for word in KNOWLEDGE_WORDS)

    if has_market:
        intents.append("market")
    if has_knowledge:
        intents.append("knowledge")
    elif has_supply:
        intents.append("supply_chain")

    commodity = _first_match(text, COMMODITIES)
    district = _first_match(text, DISTRICTS) or identity.get("district")

    if not intents and commodity:
        intents.append("market")
    if not intents:
        intents.append("unknown")

    slots: dict = {}
    if commodity:
        slots["commodity"] = commodity
    if district:
        slots["district"] = district
    if "tomorrow" in lowered or "kal" in lowered or "कल" in lowered:
        slots["date"] = "2026-12-02"
    if "pending" in lowered or "लंबित" in lowered:
        slots["status"] = "pending"

    return {"language": language, "intents": intents, "slots": slots}
