"""Client for the internal vision-service. Forwards the caller's JWT."""

from __future__ import annotations

import httpx


class VisionClient:
    def __init__(self, base_url: str, token: str, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def quality(self, image: bytes) -> dict:
        response = httpx.post(
            f"{self.base_url}/quality",
            files={"image": ("photo.jpg", image, "application/octet-stream")},
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()
