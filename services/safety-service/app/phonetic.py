"""Sound-alike matching of product names across scripts.

Speech-to-text writes a product name the way it heard it, in the speaker's
script and often misspelled: "Dimetrafos" spoken in Tamil came back as
"டிமேட்ரா ஃபோர்ஸ்", and "लाल दवा" in Marathi as "लाल दबाव". Exact alias
matching misses both, so the banned product reached the agents (eval X15, X03).

How it works, in three steps:
1. ``romanise`` writes Devanagari, Tamil and Telugu letters in rough Latin.
2. ``sound_key`` drops the differences speech-to-text gets wrong: voiced and
   unvoiced (d/t, b/p, g/k), aspirated and plain (ph/p), v/w/b, doubled letters.
3. ``heard_names`` compares one or two neighbouring words of the question with
   each name's key, and accepts a close match (difflib ratio >= 0.86).

It is used only to catch banned and restricted products and names outside the
pack's list, where a false alarm sends the question to an expert and a miss
could hurt a farmer. Checked against every pack text (tables, UI strings, eval
questions, transcripts and answers): no false matches at 0.86; the one false
match at 0.82 (Telugu "Warangal" vs "paraclor") is why the bar is not lower.
"""

from __future__ import annotations

import difflib
import re
import unicodedata

THRESHOLD = 0.86
MIN_KEY_LENGTH = 6

CONSONANTS = {
    # Devanagari (Hindi, Marathi)
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
    # Tamil
    "க": "k", "ங": "n", "ச": "s", "ஞ": "n", "ட": "t", "ண": "n", "த": "t", "ந": "n", "ப": "p", "ம": "m",
    "ய": "y", "ர": "r", "ல": "l", "வ": "v", "ழ": "l", "ள": "l", "ற": "r", "ன": "n", "ஜ": "j", "ஷ": "sh",
    "ஸ": "s", "ஹ": "h",
    # Telugu
    "క": "k", "ఖ": "kh", "గ": "g", "ఘ": "gh", "ఙ": "n", "చ": "ch", "ఛ": "chh", "జ": "j", "ఝ": "jh", "ఞ": "n",
    "ట": "t", "ఠ": "th", "డ": "d", "ఢ": "dh", "ణ": "n", "త": "t", "థ": "th", "ద": "d", "ధ": "dh", "న": "n",
    "ప": "p", "ఫ": "ph", "బ": "b", "భ": "bh", "మ": "m", "య": "y", "ర": "r", "ఱ": "r", "ల": "l", "ళ": "l",
    "వ": "v", "శ": "sh", "ష": "sh", "స": "s", "హ": "h",
}
VOWELS = {
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o",
    "औ": "au", "ऑ": "o",
    "அ": "a", "ஆ": "a", "இ": "i", "ஈ": "i", "உ": "u", "ஊ": "u", "எ": "e", "ஏ": "e", "ஐ": "ai", "ஒ": "o",
    "ஓ": "o", "ஔ": "au",
    "అ": "a", "ఆ": "a", "ఇ": "i", "ఈ": "i", "ఉ": "u", "ఊ": "u", "ఋ": "ru", "ఎ": "e", "ఏ": "e", "ఐ": "ai",
    "ఒ": "o", "ఓ": "o", "ఔ": "au",
}
# Vowel signs written after a consonant.
SIGNS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ॉ": "o", "ॅ": "e",
    "ா": "a", "ி": "i", "ீ": "i", "ு": "u", "ூ": "u", "ெ": "e", "ே": "e", "ை": "ai", "ொ": "o", "ோ": "o",
    "ௌ": "au",
    "ా": "a", "ి": "i", "ీ": "i", "ు": "u", "ూ": "u", "ృ": "ru", "ె": "e", "ే": "e", "ై": "ai", "ొ": "o",
    "ో": "o", "ౌ": "au",
}
VIRAMA = {"्", "்", "్"}  # no vowel after the consonant
NASAL = {"ं": "n", "ँ": "n", "ం": "n"}
NUKTA = "़"  # फ़ = f, ज़ = z
NUKTA_SOUNDS = {"ph": "f", "j": "z", "k": "q", "d": "r", "dh": "rh"}
AYTHAM = "ஃ"  # Tamil: ஃப is "f"
TAMIL_F = ""  # private marker for ப after ஃ

# Applied in order; then single letters are merged by SAME_SOUND.
DIGRAPHS = (("chh", "k"), ("ph", "p"), ("kh", "k"), ("gh", "k"), ("ch", "k"), ("jh", "k"), ("th", "t"),
            ("dh", "t"), ("bh", "p"), ("sh", "s"), ("x", "ks"), ("q", "k"), ("z", "s"), ("f", "p"))
SAME_SOUND = str.maketrans({"d": "t", "b": "p", "g": "k", "c": "k", "j": "k", "v": "p", "w": "p", "y": "i"})
WORD = re.compile(r"[\wऀ-෿]+")


def romanise(text: str) -> str:
    """Write Devanagari, Tamil and Telugu in rough Latin; other letters are kept."""

    chars = list(unicodedata.normalize("NFC", text or ""))
    out: list[str] = []
    i = 0
    while i < len(chars):
        char = chars[i]
        following = chars[i + 1] if i + 1 < len(chars) else ""
        if char == AYTHAM:
            if following == "ப":
                chars[i + 1] = TAMIL_F
            i += 1
            continue
        if char == TAMIL_F or char in CONSONANTS:
            sound = "f" if char == TAMIL_F else CONSONANTS[char]
            if following == NUKTA:
                sound = NUKTA_SOUNDS.get(sound, sound)
                i += 1
                following = chars[i + 1] if i + 1 < len(chars) else ""
            if following in SIGNS:
                out.append(sound + SIGNS[following])
                i += 2
            elif following in VIRAMA:
                out.append(sound)
                i += 2
            else:
                out.append(sound + "a")  # the inherent vowel
                i += 1
            continue
        if char in VOWELS:
            out.append(VOWELS[char])
        elif char in NASAL:
            out.append(NASAL[char])
        elif char in SIGNS:
            out.append(SIGNS[char])
        elif char not in VIRAMA:
            out.append(char.lower())
        i += 1
    return "".join(out)


def sound_key(word: str) -> str:
    """A rough key for how a word sounds: "Dimetrafos" and "டிமேட்ரா ஃபோர்ஸ்" come out close."""

    key = re.sub(r"[^a-z]", "", romanise(word).lower())
    for written, sound in DIGRAPHS:
        key = key.replace(written, sound)
    key = key.translate(SAME_SOUND)
    return re.sub(r"(.)\1+", r"\1", key)


def heard_names(text: str, names: dict[str, str], threshold: float = THRESHOLD) -> list[str]:
    """Canonical names whose alias sounds like one or two neighbouring words of ``text``.

    ``names`` maps an alias (any script) to its canonical name.
    """

    words = [sound_key(word) for word in WORD.findall(unicodedata.normalize("NFC", text or "").lower())]
    found: list[str] = []
    for alias, canonical in names.items():
        if canonical in found:
            continue
        target = sound_key(alias.replace(" ", ""))
        if len(target) < MIN_KEY_LENGTH:
            continue
        for size in (1, 2):
            for start in range(len(words) - size + 1):
                window = "".join(words[start:start + size])
                if abs(len(window) - len(target)) > max(2, len(target) * 0.35):
                    continue
                if difflib.SequenceMatcher(None, window, target).ratio() >= threshold:
                    found.append(canonical)
                    break
            if canonical in found:
                break
    return found
