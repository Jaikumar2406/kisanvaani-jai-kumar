"""Safety gates (M7). The rules live in safety-service; this is the client.

Fail closed (SAFETY_DESIGN section 7): if the service cannot be reached or
answers with an error, no draft is released. The caller gets an escalation
verdict and, for a farmer, a ticket.
"""

from __future__ import annotations

import httpx

from common.models import Verdict

# Shown only when safety-service itself is down, so it cannot come from its templates.
FAIL_CLOSED = {
    "en": "I cannot check this answer for safety right now, so I am not sending it. I have passed your question to an expert, who will reply here.",
    "hi": "मैं अभी इस जवाब की सुरक्षा जाँच नहीं कर पा रहा, इसलिए इसे नहीं भेज रहा। आपका सवाल एक विशेषज्ञ (expert) को भेज दिया है।",
    "mr": "मी आत्ता या उत्तराची सुरक्षा तपासू शकत नाही, म्हणून ते पाठवत नाही. तुमचा प्रश्न तज्ज्ञाकडे (expert) पाठवला आहे.",
    "te": "ఈ సమాధానాన్ని ఇప్పుడు భద్రత కోసం తనిఖీ చేయలేకపోతున్నాను, కాబట్టి పంపడం లేదు. మీ ప్రశ్నను నిపుణుడికి (expert) పంపాను.",
    "ta": "இந்தப் பதிலை இப்போது பாதுகாப்புக்காகச் சரிபார்க்க முடியவில்லை, எனவே அனுப்பவில்லை. உங்கள் கேள்வியை நிபுணருக்கு (expert) அனுப்பியுள்ளேன்.",
}


def fail_closed(language: str, domain: str = "crop_health") -> Verdict:
    return Verdict(
        verdict="ESCALATE",
        rule_id="SAFETY_DOWN",
        message_key="fail_closed",
        details={
            "message": FAIL_CLOSED.get(language) or FAIL_CLOSED["en"],
            "domain": domain,
            "ticket_line": "Ticket: {ticket_id}.",
        },
    )


class SafetyClient:
    def __init__(self, base_url: str, token: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def _post(self, path: str, body: dict) -> Verdict:
        response = httpx.post(
            f"{self.base_url}{path}",
            json=body,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return Verdict.model_validate(response.json())

    def check_input(self, body: dict) -> Verdict:
        return self._post("/check/input", body)

    def check_output(self, body: dict) -> Verdict:
        return self._post("/check/output", body)


def guarded(call, body: dict, language: str) -> Verdict:
    """Run a safety call; any failure becomes the fail-closed escalation."""

    try:
        return call(body)
    except Exception:  # noqa: BLE001 - every failure must fail closed
        return fail_closed(language)
