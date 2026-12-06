"""Meaning-based search over current document chunks."""

from __future__ import annotations

from qdrant_client import QdrantClient
from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue

from .chunker import citation
from .config import Settings

MAX_K = 10


def _filter(
    language: str | None,
    domain: str | None,
    crop: str | None,
    include_superseded: bool,
) -> Filter:
    must = []
    if not include_superseded:
        must.append(FieldCondition(key="is_current", match=MatchValue(value=True)))
    if language and language not in ("multi",):
        must.append(FieldCondition(key="language", match=MatchValue(value=language)))
    if domain:
        must.append(FieldCondition(key="domains", match=MatchAny(any=[domain])))
    if crop:
        must.append(FieldCondition(key="crop", match=MatchValue(value=crop)))
    return Filter(must=must)


def search_chunks(
    client: QdrantClient,
    settings: Settings,
    embedder,
    query: str,
    language: str | None = None,
    domain: str | None = None,
    crop: str | None = None,
    k: int | None = None,
    include_superseded: bool = False,
) -> dict:
    limit = min(max(k or settings.rag_top_k, 1), MAX_K)
    vector = embedder.embed_query(query)
    response = client.query_points(
        collection_name=settings.qdrant_collection,
        query=vector,
        query_filter=_filter(language, domain, crop, include_superseded),
        limit=limit,
        with_payload=True,
    )
    points = response.points or []
    results = []
    for point in points:
        payload = point.payload or {}
        results.append(
            {
                "doc_id": payload.get("doc_id"),
                "title": payload.get("title"),
                "section": payload.get("section"),
                "page": payload.get("page"),
                "score": round(float(point.score), 4),
                "citation": citation(payload),
                "file_name": payload.get("file_name"),
                "language": payload.get("language"),
                "crop": payload.get("crop"),
                "version": payload.get("version"),
                "effective_from": payload.get("effective_from"),
                "is_current": payload.get("is_current"),
                "text": payload.get("text", ""),
            }
        )

    best = results[0]["score"] if results else 0.0
    relevant = [result for result in results if result["score"] >= settings.rag_min_score]
    status = "ok" if relevant else "no_knowledge"
    return {
        "status": status,
        "query": query,
        "best_score": best,
        "results": relevant,
    }
