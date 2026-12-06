"""Internal search API. The orchestrator calls /search with the user's JWT."""

from __future__ import annotations

import asyncio

import httpx
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from .config import get_settings
from .deps import get_claims
from .embed import Embedder
from .ingest import run_ingest
from .search import search_chunks
from .store import indexed_count, make_client

app = FastAPI(title="KisanVaani RAG", version="0.1.0")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1)
    language: str | None = None
    domain: str | None = None
    crop: str | None = None
    k: int | None = Field(default=None, ge=1, le=10)
    include_superseded: bool = False


@app.get("/health")
def health() -> dict:
    settings = get_settings()
    provider = settings.rag_embed_provider
    if provider == "auto":
        provider = "gemini" if settings.gemini_api_key else "hash"
    try:
        client = make_client(settings)
        names = [item.name for item in client.get_collections().collections]
        count = indexed_count(client, settings)
        return {
            "status": "ok",
            "qdrant": "ok",
            "collection": settings.qdrant_collection,
            "indexed": settings.qdrant_collection in names,
            "chunks": count,
            "embedder": provider,
        }
    except Exception:
        return {"status": "degraded", "qdrant": "unavailable", "embedder": provider}


@app.post("/search")
def search(body: SearchRequest, claims: dict = Depends(get_claims)) -> dict:
    if body.include_superseded and claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="admin_only")
    settings = get_settings()
    client = make_client(settings)
    embedder = Embedder.from_settings(settings)
    try:
        return search_chunks(
            client,
            settings,
            embedder,
            body.query,
            language=body.language,
            domain=body.domain,
            crop=body.crop,
            k=body.k,
            include_superseded=body.include_superseded,
        )
    except RuntimeError as exc:
        detail = str(exc)
        status = 503 if detail in ("embed_not_configured", "tesseract_not_installed") else 502
        raise HTTPException(status_code=status, detail=detail) from exc
    except (httpx.HTTPError, Exception) as exc:
        raise HTTPException(status_code=503, detail="qdrant_unavailable") from exc
    finally:
        embedder.close()


@app.post("/ingest")
async def ingest(force: bool = False, claims: dict = Depends(get_claims)) -> dict:
    if claims.get("role") != "admin":
        raise HTTPException(status_code=403, detail="admin_only")
    return await asyncio.to_thread(run_ingest, get_settings(), force)
