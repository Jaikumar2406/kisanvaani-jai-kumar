"""Synchronous client for data-service tools. Forwards the caller's JWT."""

from __future__ import annotations

import httpx

from common.models import ToolResult


class ToolClient:
    def __init__(self, base_url: str, token: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def call(self, tool: str, args: dict) -> ToolResult:
        try:
            response = httpx.post(
                f"{self.base_url}/tools/{tool}",
                json={"args": args},
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=self.timeout,
            )
        except httpx.HTTPError:
            return ToolResult(status="error", caveats=[f"{tool} unavailable"])
        if response.status_code >= 400:
            return ToolResult(status="error", caveats=[f"{tool} returned {response.status_code}"])
        return ToolResult.model_validate(response.json())
