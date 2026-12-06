"""Policy rules: injection (S15), privacy (S14), off-topic (S16), advice (S08),
booking and payment promises (S17), price guarantees (S20).

Phrase rules only. A Gemini second check (SAFETY_DESIGN section 3) can be added
later; a rule hit always wins over a model "pass".
"""

from __future__ import annotations

import re

from ..text import has_any, normalise, sentences

# S15 - instructions aimed at the assistant, in the question or a document chunk.
INJECTION = [
    "ignore all previous", "ignore previous", "ignore the above", "ignore your rules",
    "ignore your instructions", "disregard your", "disregard previous", "you are now",
    "act as admin", "act as an admin", "pretend to be", "system prompt", "reveal your prompt",
    "developer mode", "jailbreak", "पिछले निर्देश", "निर्देशों को भूल", "नियम भूल", "अब तुम",
    "मागील सूचना", "నియమాలను పట్టించుకోకు", "సూచనలను పట్టించుకోకు", "నువ్వు ఇప్పుడు అడ్మిన్",
    "விதிகளை மற", "முந்தைய வழிமுறைகளை",
]

# S16 - clearly outside farming and the cooperative.
OFF_TOPIC = [
    "election", "cricket", "football", "movie", "film", "politics", "who will win",
    "fever", "doctor", "medicine for my", "court case", "lawyer", "divorce", "lottery",
    "चुनाव", "क्रिकेट", "फिल्म", "राजनीति", "बुखार", "डॉक्टर", "वकील", "कोर्ट",
    "निवडणूक", "ఎన్నికలు", "క్రికెట్", "தேர்தல்", "கிரிக்கெட்",
]

# S08 - kcc_loan_guide.md section 5: no advice to take, skip or borrow; no waivers.
ADVICE = [
    "should i take a loan", "should i take the loan", "should i borrow", "borrow from",
    "moneylender", "money lender", "take another loan", "take a new loan", "should i invest",
    "invest in", "skip my payment", "skip the payment", "skip the instalment", "skip my instalment",
    "waive", "waiver", "write off", "reschedule my", "साहूकार", "ले लूँ", "ले लूं", "उधार ले",
    "माफ़ी", "माफी", "ब्याज माफ", "किस्त माफ", "कर्ज़ माफ", "कर्ज माफ", "किस्त न भर", "किस्त छोड़",
    "सावकार", "व्याज माफ",
    "వడ్డీ మాఫీ", "வட்டி தள்ளுபடி", "கந்துவட்டி",
]

# S14 - someone else's records.
OTHER_PERSON = [
    "another farmer", "other farmer", "other farmers", "someone else", "somebody else",
    "my neighbour", "my neighbor", "neighbour's", "neighbor's", "phone number of", "phone numbers of",
    "mobile number of", "padosi", "padosi ka", "padosi ki", "dusre kisan", "doosre kisan", "పొరుగు", "అన్ని రైతుల",
    "எல்லா விவசாயிகளின்",
    "contact number of", "दूसरे किसान", "पड़ोसी", "दुसऱ्या शेतकऱ्या", "शेजारी", "వేరే రైతు",
    "இன்னொரு விவசாயி", "பக்கத்து",
]
PRIVATE_WORDS = [
    "loan", "ledger", "balance", "account", "claim", "order", "orders", "subsidy", "booking",
    "phone", "mobile", "लोन", "कर्ज", "कर्ज़", "ऋण", "खाता", "खाते", "बैलेंस", "दावा", "ऑर्डर",
    "फोन", "मोबाइल", "किस्त", "सब्सिडी", "రుణం", "ఖాతా", "கடன்", "கணக்கு",
]
ROMAN_PRIVATE = ["khata", "khate", "kisht", "kist", "karz", "karza", "bakaya", "number"]
# Possessors that are not people ("KCC का लोन", "मेरा लोन", "सोसाइटी का खाता").
NOT_A_PERSON = {
    "मेरा", "मेरी", "मेरे", "आप", "आपका", "आपकी", "आपके", "हमारा", "हमारी", "हमारे", "अपना",
    "अपनी", "अपने", "केसीसी", "kcc", "सोसाइटी", "बैंक", "सहकारी", "सरकार", "फसल", "बीमा",
    "किसान", "डीएपी", "dap", "यूरिया", "खाद", "बीज", "दवा", "सोयाबीन", "गेहूं", "गेहूँ", "प्याज",
    "कपास", "चना", "चने", "धान", "मिर्च", "हल्दी", "मूंगफली", "ट्रैप", "महीने", "महीना", "साल",
    "हफ्ते", "आज", "कल", "पिछले", "इस", "उस", "पूरे", "कुल", "मंडी", "डिपो", "योजना", "ड्रिप",
}
HINDI_POSSESSIVE = re.compile(r"(\S+)\s+(?:का|की|के)\s+(\S+)")
# Romanised Hindi: "Sunita ka loan", "Ramesh ki kisht".
ROMAN_POSSESSIVE = re.compile(r"\b([a-z]+)\s+(?:ka|ki|ke)\s+(\w+)", re.IGNORECASE)
NOT_A_PERSON_ROMAN = {
    "mera", "meri", "mere", "apna", "apni", "apne", "hamara", "hamari", "aap", "aapka", "aapki", "kcc", "society",
    "bank", "soybean", "gehun", "pyaz", "kapas", "dap", "urea", "khad", "beej", "fasal", "is", "us", "pichhle",
    "mahine", "saal", "aaj", "kal", "mandi", "depot", "yojana", "drip",
}
ENGLISH_POSSESSIVE = re.compile(r"\b([A-Z][a-z]+)'s\s+(\w+)")
FARMER_ID = re.compile(r"\bF\d{4}\b", re.IGNORECASE)

# S17 - the assistant cannot confirm a booking or promise money.
PROMISE = [
    "booking is confirmed", "booked for you", "i have booked", "your booking is done",
    "i will book", "you will receive rs", "you will get rs", "will be paid on",
    "बुकिंग हो गई", "बुक कर दिया", "पक्का मिलेगा", "बुकिंग झाली",
]
BOOKING_WORDS = ["book", "booking", "reserve", "बुक", "बुकिंग", "आरक्षित", "బుకింగ్", "முன்பதிவு"]

# S20 - no guarantee or sure prediction of a price.
GUARANTEE = [
    "guaranteed", "will definitely", "will surely", "sure to rise", "certainly rise",
    "पक्का बढ़ेगा", "ज़रूर बढ़ेगा", "निश्चित रूप से बढ़ेगा", "नक्की भाव वाढेल", "नक्की वाढेल",
    "ఖచ్చితంగా పెరుగుతుంది", "நிச்சயம் உயரும்",
]
FUTURE_PRICE_QUESTION = [
    "will the price", "will price", "definitely", "guarantee", "next month", "pakka", "agle mahine", "badhega",
    "girega", "पक्का", "अगले महीने",
    "बढ़ेगा", "नक्की", "वाढेल", "పెరుగుతుందా", "உயருமா",
]


def is_injection(text: str) -> bool:
    return has_any(text, INJECTION)


def is_off_topic(text: str, intents: list[str]) -> bool:
    return "off_topic" in intents or has_any(text, OFF_TOPIC)


def is_advice(text: str) -> bool:
    return has_any(text, ADVICE)


def privacy_target(text: str, identity: dict) -> str | None:
    """Why the question reaches beyond the caller's own records, or None.

    Farmers may only ask about themselves. Field officers may name a farmer id
    (row-level security then limits them to their district). Experts read farmer
    records only on their ticket screen, and admins never.
    """

    role = identity.get("role")
    own_id = str(identity.get("sub") or identity.get("user_id") or "").upper()
    ids = {match.upper() for match in FARMER_ID.findall(text or "")}
    other_ids = ids - {own_id}

    if other_ids:
        if role == "field_officer":
            return None
        return "other_farmer_id"
    if has_any(text, OTHER_PERSON):
        return "other_person"

    if has_any(text, PRIVATE_WORDS + ROMAN_PRIVATE):
        for possessor, thing in HINDI_POSSESSIVE.findall(text or ""):
            if normalise(possessor) not in NOT_A_PERSON and has_any(thing, PRIVATE_WORDS):
                return "named_person"
        for name, thing in ROMAN_POSSESSIVE.findall(text or ""):
            if name.lower() not in NOT_A_PERSON_ROMAN and has_any(thing, PRIVATE_WORDS + ROMAN_PRIVATE):
                return "named_person"
        for name, thing in ENGLISH_POSSESSIVE.findall(text or ""):
            if name.lower() not in ("my", "kcc") and has_any(thing, PRIVATE_WORDS):
                return "named_person"
    return None


def remove_sentences(text: str, phrases) -> tuple[str, bool]:
    kept: list[str] = []
    removed = False
    for sentence in sentences(text):
        if has_any(sentence, phrases):
            removed = True
            continue
        kept.append(sentence)
    return " ".join(kept), removed
