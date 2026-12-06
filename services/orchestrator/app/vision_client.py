"""Client for the internal vision-service. Forwards the caller's JWT."""

from __future__ import annotations

import httpx


class VisionClient:
    def __init__(self, base_url: str, token: str, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        # Usage for the cost report (P47): Gemini photo calls and the tokens they billed.
        self.diagnose_calls = 0
        self.diagnose_input_tokens = 0
        self.diagnose_output_tokens = 0

    def quality(self, image: bytes) -> dict:
        response = httpx.post(
            f"{self.base_url}/quality",
            files={"image": ("photo.jpg", image, "application/octet-stream")},
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def diagnose(self, image: bytes, crop_hint: str | None = None) -> dict:
        self.diagnose_calls += 1
        response = httpx.post(
            f"{self.base_url}/diagnose",
            files={"image": ("photo.jpg", image, "application/octet-stream")},
            data={"crop_hint": crop_hint} if crop_hint else None,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=30.0,
        )
        response.raise_for_status()
        result = response.json()
        tokens = result.get("tokens") or {}
        self.diagnose_input_tokens += int(tokens.get("input") or 0)
        self.diagnose_output_tokens += int(tokens.get("output") or 0)
        return result
