"""Qdrant collection management and point upserts."""

from __future__ import annotations

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from .config import Settings


def make_client(settings: Settings) -> QdrantClient:
    return QdrantClient(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key or None,
        timeout=settings.request_timeout_seconds,
    )


def recreate_collection(client: QdrantClient, settings: Settings) -> None:
    client.recreate_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=VectorParams(size=settings.rag_embed_dim, distance=Distance.COSINE),
    )
    for field, schema in (
        ("is_current", PayloadSchemaType.BOOL),
        ("language", PayloadSchemaType.KEYWORD),
        ("domains", PayloadSchemaType.KEYWORD),
        ("crop", PayloadSchemaType.KEYWORD),
        ("doc_id", PayloadSchemaType.KEYWORD),
    ):
        client.create_payload_index(
            collection_name=settings.qdrant_collection,
            field_name=field,
            field_schema=schema,
            wait=True,
        )


def upsert_chunks(
    client: QdrantClient,
    settings: Settings,
    chunks: list[dict],
    vectors: list[list[float]],
    batch_size: int = 64,
) -> int:
    if len(chunks) != len(vectors):
        raise ValueError("chunks and vectors differ in length")
    points = [
        PointStruct(id=chunk["id"], vector=vector, payload=chunk)
        for chunk, vector in zip(chunks, vectors)
    ]
    for start in range(0, len(points), batch_size):
        client.upsert(
            collection_name=settings.qdrant_collection,
            points=points[start : start + batch_size],
            wait=True,
        )
    return len(points)


def indexed_count(client: QdrantClient, settings: Settings) -> int:
    try:
        return client.count(settings.qdrant_collection, exact=True).count
    except Exception:
        return 0
