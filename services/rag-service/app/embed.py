"""Embedding backends.

Gemini's multilingual embedding is used by default because it needs no model
download in the image and works across Hindi, Marathi, Telugu, Tamil and English.
A deterministic hashing backend keeps ingest and tests usable without any key.
"""

from __future__ import annotations

import hashlib
import math
import re
import time

import httpx

from .config import Settings

TOKEN = re.compile(r"\w+", re.UNICODE)


def _normalise(vector: list[float]) -> list[float]:
    length = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / length for value in vector]


def hash_embedding(text: str, dimensions: int) -> list[float]:
    vector = [0.0] * dimensions
    lowered = (text or "").lower()
    words = TOKEN.findall(lowered)
    features = words + [lowered[i : i + 3] for i in range(max(0, len(lowered) - 2))]
    for feature in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimensions
        vector[bucket] += 1.0
    return _normalise(vector)


class Embedder:
    def __init__(self, settings: Settings, client: httpx.Client | None = None):
        self.settings = settings
        provider = (settings.rag_embed_provider or "auto").lower()
        if provider == "auto":
            provider = "gemini" if settings.gemini_api_key else "hash"
        self.provider = provider
        self.model = settings.rag_embed_model
        self.dimensions = settings.rag_embed_dim
        self._client = client
        self._owns_client = client is None

    @classmethod
    def from_settings(cls, settings: Settings) -> "Embedder":
        return cls(settings)

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(timeout=self.settings.request_timeout_seconds)
        return self._client

    def close(self) -> None:
        if self._owns_client and self._client is not None:
            self._client.close()

    def _gemini_batch(self, texts: list[str]) -> list[list[float]]:
        url = f"{self.settings.gemini_base_url}/models/{self.model}:batchEmbedContents"
        body = {
            "requests": [
                {
                    "model": f"models/{self.model}",
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": self.dimensions,
                }
                for text in texts
            ]
        }
        headers = {"x-goog-api-key": self.settings.gemini_api_key}
        last_error = ""
        for attempt in range(3):
            response = self._http().post(url, json=body, headers=headers)
            if response.status_code == 200:
                embeddings = [item["values"] for item in response.json().get("embeddings", [])]
                if len(embeddings) != len(texts):
                    raise RuntimeError("embedding_count_mismatch")
                for vector in embeddings:
                    if len(vector) != self.dimensions:
                        raise RuntimeError("embedding_dimension_mismatch")
                return embeddings
            last_error = f"embedding_error:{response.status_code}"
            if response.status_code not in (429, 500, 502, 503, 504):
                break
            time.sleep(2 * (attempt + 1))
        raise RuntimeError(last_error)

    def embed_documents(self, texts: list[str], batch_size: int = 50) -> list[list[float]]:
        if self.provider == "hash":
            return [hash_embedding(text, self.dimensions) for text in texts]
        if not self.settings.gemini_api_key:
            raise RuntimeError("embed_not_configured")
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            vectors.extend(self._gemini_batch(texts[start : start + batch_size]))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]
