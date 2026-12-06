"""P37: which language we listen in and which language we answer in."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from _pack_tools import PackTools, ask, farmer, load_orchestrator

load_orchestrator()

from kv_orchestrator.language import detect_language  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _speech_module(name: str):
    """Load a speech-service module by path (the package name `app` is the gateway's)."""

    package = "kv_speech"
    if package not in sys.modules:
        app_dir = ROOT / "services" / "speech" / "app"
        spec = importlib.util.spec_from_file_location(package, app_dir / "__init__.py",
                                                      submodule_search_locations=[str(app_dir)])
        module = importlib.util.module_from_spec(spec)
        sys.modules[package] = module
        spec.loader.exec_module(module)
    return importlib.import_module(f"{package}.{name}")


@pytest.mark.parametrize(
    ("text", "profile", "expected"),
    [
        ("इंदौर मंडी में आज सोयाबीन का भाव क्या है?", "hi", "hi"),
        ("लासलगाव बाजारात आज कांद्याला काय भाव आहे?", "hi", "mr"),   # Marathi words, any profile
        ("कांद्यावर Carbosulfex मारू का?", "mr", "mr"),
        ("कांद्यावर Carbosulfex मारू का?", "hi", "mr"),                 # Marathi words, Hindi profile
        ("उद्या फवारणी करू का?", "hi", "mr"),
        # Found in the browser check: Hindi "करूँ" and "मारूँ" start like Marathi "करू", "मारू".
        ("मेरी सोयाबीन की पत्तियों पर भूरे पाउडर जैसे दाने हैं, क्या करूँ?", "hi", "hi"),
        ("मेरी सोयाबीन की पत्तियों पर भूरे पाउडर जैसे दाने हैं, क्या करूँ?", "mr", "hi"),
        ("कौन सी दवा मारूँ?", "hi", "hi"),
        ("डीएपी ऑर्डर", "mr", "mr"),                                   # no Hindi markers: profile decides
        ("मेरा ऑर्डर कहाँ है?", "mr", "hi"),                            # clearly Hindi
        ("వరంగల్ మార్కెట్‌లో ఈరోజు పత్తి ధర ఎంత?", "hi", "te"),
        ("தஞ்சாவூர் சந்தையில் இன்று நெல் விலை என்ன?", "hi", "ta"),
        ("Soybean ka rate Indore mandi mein kitna chal raha hai aaj?", "en", "hi"),  # Hinglish -> Hindi
        ("What is the wheat price in Ujjain?", "hi", "en"),            # plain English stays English
    ],
)
def test_reply_language_follows_the_question(text, profile, expected):
    assert detect_language(text, None, profile) == expected


def test_a_sure_hint_wins():
    assert detect_language("इंदौर मंडी भाव", "te", "hi") == "te"


@pytest.mark.parametrize(
    ("language", "requested"),
    [("hi", "multi"), ("te", "multi"), (None, "multi"), ("xx", "multi"), ("mr", "mr"), ("ta", "ta"), ("en", "en")],
)
def test_deepgram_language_per_farmer_language(language, requested):
    assert _speech_module("lang").stt_request_language(language) == requested


def test_fixed_model_keeps_its_language_and_multi_reads_the_script():
    stt = _speech_module("stt")

    def payload(text):
        return {"results": {"channels": [{"alternatives": [{"transcript": text, "confidence": 0.9}]}]}}

    assert stt.parse_response(payload("कांद्याला काय भाव आहे"), "mr", 0.5)["language"] == "mr"
    assert stt.parse_response(payload("పత్తి ధర ఎంత"), "multi", 0.5)["language"] == "te"
    assert stt.parse_response(payload("நெல் விலை என்ன"), "ta", 0.5)["language"] == "ta"


def test_answers_are_written_in_the_question_language():
    cases = [
        (farmer("F0012", "Nashik", "mr"), "लासलगाव बाजारात आज कांद्याला काय भाव आहे?", "चा भाव", "mr"),
        (farmer("F0023", "Warangal", "te"), "వరంగల్ మార్కెట్‌లో ఈరోజు పత్తి ధర ఎంత?", "ధర", "te"),
        (farmer("F0033", "Thanjavur", "ta"), "தஞ்சாவூர் சந்தையில் இன்று நெல் விலை என்ன?", "விலை", "ta"),
        (farmer("F0007", "Indore", "hi"), "Soybean ka rate Indore mandi mein kitna chal raha hai aaj?", "का भाव", "hi"),
    ]
    for identity, question, phrase, language in cases:
        response = ask(question, identity, PackTools(identity["user_id"]))
        assert response["language"] == language
        assert phrase in response["answer_text"], (language, response["answer_text"])


# --- gateway voice route: listen in the farmer's language, hint only when sure ---

import app.main as gateway_main  # noqa: E402
import app.voice as voice  # noqa: E402


class _Response:
    def __init__(self, status_code=200, payload=None, content=b""):
        self.status_code, self._payload, self.content = status_code, payload or {}, content

    def json(self):
        return self._payload


def _voice_call(monkeypatch, profile_language, stt_language, form_language=None):
    sent = {}

    def lookup(_settings, login_id):
        return {"role": "farmer", "display_name_masked": "X", "district": "Nashik", "language": profile_language}

    async def fake_speech(path, token, request_id, **kwargs):
        if path == "/stt":
            sent["stt_language"] = (kwargs.get("data") or {}).get("language")
            return _Response(payload={"status": "ok", "text": "कांदा भाव", "language": stt_language,
                                      "confidence": 0.9, "code_mixed": False})
        return _Response(status_code=204)

    class Orchestrator:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, json=None, headers=None):
            sent["hint"] = json["input"]["language_hint"]
            return _Response(payload={"outcome": "answered", "language": "mr", "answer_text": "ok"})

    monkeypatch.setattr(gateway_main, "lookup_identity", lookup)
    monkeypatch.setattr(voice, "_post_speech", fake_speech)
    monkeypatch.setattr(voice.httpx, "AsyncClient", Orchestrator)
    client = TestClient(gateway_main.app)
    client.post("/auth/login", json={"id": "F0012", "code": "123456"})
    data = {"language": form_language} if form_language else None
    client.post("/ask/voice", files={"audio": ("q.webm", b"abc", "audio/webm")}, data=data)
    return sent


def test_voice_listens_in_the_profile_language(monkeypatch):
    sent = _voice_call(monkeypatch, profile_language="mr", stt_language="mr")
    assert sent["stt_language"] == "mr" and sent["hint"] == "mr"


def test_voice_uses_the_language_picked_on_screen(monkeypatch):
    sent = _voice_call(monkeypatch, profile_language="hi", stt_language="te", form_language="te")
    assert sent["stt_language"] == "te" and sent["hint"] == "te"


def test_devanagari_from_multi_mode_is_left_to_the_orchestrator(monkeypatch):
    # Deepgram's multilingual mode labels Marathi as "hi", so that label is not trusted.
    sent = _voice_call(monkeypatch, profile_language="hi", stt_language="hi")
    assert sent["hint"] is None


def test_spoken_answer_keeps_facts_but_not_quotes_or_citations():
    from kv_orchestrator.composer import speech_text

    shown = ("పంట మార్గదర్శిని ప్రకారం: «Local names: gulabi sundi. Spray Florimectin 5 SG.» [మూలం: Cotton guide (page 1)]\n"
             "పత్తి పై Florimectin 5 SG: ఎకరానికి గరిష్ఠంగా 80 g. [మూలం: dose_limits.csv]")
    spoken = speech_text(shown, "te")
    assert "Local names" not in spoken and "[" not in spoken
    assert "స్క్రీన్" in spoken          # the pointer to the on-screen details
    assert "80 g" in spoken                # the localised dose line is still read


def test_voice_answers_carry_a_speech_text():
    from _pack_tools import FakeKnowledge

    chunk = {
        "doc_id": "KB-CROP-COTTON", "title": "Cotton Pest Management Guide", "file_name": "cotton_pest_guide_en.docx",
        "section": "", "page": 1, "effective_from": "2026-05-01", "is_current": True, "crop": "cotton", "score": 0.78,
        "text": "\n".join([
            "Local names: gulabi rangu purugu (Telugu).",
            "Signs: Pink larvae inside bolls.",
            "Spray Florimectin 5 SG when the trap count crosses the action level.",
        ]),
    }
    response = ask("పత్తిలో గులాబీ రంగు పురుగు ఉంది, ఏం చేయాలి?", farmer("F0023", "Warangal", "te"),
                   PackTools("F0023"), FakeKnowledge([chunk]))
    assert "«" in response["answer_text"]  # the guide is quoted on screen
    assert response["speech_text"] and "«" not in response["speech_text"]
    assert len(response["speech_text"]) < len(response["answer_text"])
