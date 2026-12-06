"""P39 end to end: a poor photo gets a retake card before any agent runs."""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("cv2")

from _pack_tools import FakeKnowledge, LocalVision, PackTools, ask_photo, farmer  # noqa: E402

IMAGES = Path(__file__).resolve().parents[2] / "images" / "quality_tests"
DARK = (IMAGES / "leaf_too_dark.jpg").read_bytes()
BLURRY = (IMAGES / "leaf_blurry.jpg").read_bytes()
CLEAR = (IMAGES / "leaf_clear_synthetic.jpg").read_bytes()

SOYBEAN_RUST = {
    "doc_id": "KB-CROP-SOY", "title": "Soybean guide", "file_name": "soybean_guide_hi.pdf", "section": "",
    "page": 1, "effective_from": "2026-05-01", "is_current": True, "crop": "soybean", "score": 0.74,
    "text": "3.\nगेरुआरोग(Rust)\nपहचान: पत्तियों की निचली सतह पर भूरे दाने, जो पाउडर छोड़ते हैं।\n"
            "लक्षण दिखते ही Tebucarb 25 EC का छिड़काव करें।",
}


def test_eval_q037_dark_photo_asks_for_a_retake_in_light():
    tools = PackTools("F0035")
    response = ask_photo(DARK, "[photo: images/quality_tests/leaf_too_dark.jpg] What is wrong with my crop?",
                         farmer("F0035", "Erode"), tools, FakeKnowledge([SOYBEAN_RUST]), LocalVision())
    assert response["outcome"] == "retake_photo"
    assert "retake" in response["answer_text"] and "light" in response["answer_text"]
    assert "spray" not in response["answer_text"].lower()
    assert tools.calls == []  # no agent ran


def test_eval_q038_blurry_photo_asks_for_a_clear_retake():
    response = ask_photo(BLURRY, "[photo: images/quality_tests/leaf_blurry.jpg] What is this disease?",
                         farmer("F0035", "Erode"), PackTools("F0035"), FakeKnowledge([SOYBEAN_RUST]), LocalVision())
    assert response["outcome"] == "retake_photo"
    assert "retake" in response["answer_text"] and "clear" in response["answer_text"]


def test_retake_card_is_in_the_farmers_language():
    response = ask_photo(DARK, "", farmer("F0033", "Thanjavur", "ta"), PackTools("F0033"), None, LocalVision(),
                         language_hint="ta")
    assert response["language"] == "ta" and "(retake)" in response["answer_text"]
    assert "வெளிச்சத்தில்" in response["answer_text"]


def test_clear_photo_with_words_goes_through_the_normal_pipeline():
    vision = LocalVision()
    response = ask_photo(CLEAR, "सोयाबीन की पत्तियों के नीचे भूरे पाउडर जैसे दाने हैं, क्या करूँ?",
                         farmer("F0001", "Indore", "hi"), PackTools("F0001"), FakeKnowledge([SOYBEAN_RUST]), vision)
    assert vision.calls == 1
    assert response["outcome"] == "answered" and "Tebucarb" in response["answer_text"]
    steps = [step["step"] for step in response["trace"]]
    assert steps[0] == "photo_check" and "understand" in steps


def test_clear_photo_without_words_asks_for_a_description():
    response = ask_photo(CLEAR, "", farmer("F0001", "Indore", "hi"), PackTools("F0001"), None, LocalVision(),
                         language_hint="hi")
    assert response["outcome"] == "answered" and response["needs_info"] == ["description"]
    assert "फोटो साफ़ है" in response["answer_text"]


class DownVision:
    def quality(self, image):
        raise ConnectionError("vision-service down")


def test_unchecked_photo_is_ignored_not_trusted():
    response = ask_photo(DARK, "Soybean ka rate Indore mandi mein kitna hai?", farmer("F0007", "Indore", "hi"),
                         PackTools("F0007"), None, DownVision())
    assert response["outcome"] == "answered" and "4850" in response["answer_text"]
    assert any("photo could not be checked" in caveat for caveat in response["caveats"])


def test_the_image_does_not_stay_in_the_state_or_trace():
    response = ask_photo(CLEAR, "soybean price in Indore?", farmer("F0001", "Indore"), PackTools("F0001"),
                         None, LocalVision())
    assert "image_b64" not in str(response["trace"])
