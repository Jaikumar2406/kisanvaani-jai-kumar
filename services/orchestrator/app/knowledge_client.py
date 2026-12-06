"""Synchronous client for the internal RAG service. Forwards the caller's JWT."""

from __future__ import annotations

import httpx


class KnowledgeClient:
    def __init__(self, base_url: str, token: str, timeout: float = 20.0):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout

    def search(
        self,
        query: str,
        k: int | None = None,
        include_superseded: bool = False,
        domain: str | None = None,
    ) -> dict:
        body: dict = {"query": query, "include_superseded": include_superseded}
        if k is not None:
            body["k"] = k
        if domain:
            body["domain"] = domain
        try:
            response = httpx.post(
                f"{self.base_url}/search",
                json=body,
                headers={"Authorization": f"Bearer {self.token}"},
                timeout=self.timeout,
            )
        except httpx.HTTPError:
            return {"status": "error", "results": [], "caveat": "knowledge unavailable"}
        if response.status_code == 401:
            return {"status": "error", "results": [], "caveat": "knowledge unauthenticated"}
        if response.status_code >= 400:
            return {
                "status": "error",
                "results": [],
                "caveat": f"knowledge returned {response.status_code}",
            }
        return response.json()
