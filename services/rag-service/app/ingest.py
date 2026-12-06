"""Build or refresh the Qdrant index from the knowledge pack."""

from __future__ import annotations

import argparse
from datetime import date

from .chunker import chunk_documents
from .config import Settings, get_settings
from .embed import Embedder
from .ocr import ocr_pdf
from .parsers import parse_documents
from .store import indexed_count, make_client, recreate_collection, upsert_chunks


def run_ingest(settings: Settings | None = None, force: bool = False, log=print) -> dict:
    settings = settings or get_settings()
    client = make_client(settings)
    if not force and settings.ingest_skip_if_indexed and indexed_count(client, settings) > 0:
        count = indexed_count(client, settings)
        log(f"index already has {count} chunks; use --force to rebuild")
        return {"status": "skipped", "chunks": count}

    fixed_date = date.fromisoformat(settings.fixed_now[:10])
    documents = parse_documents(settings.knowledge_dir, fixed_date)
    for document in documents:
        if document.get("needs_ocr"):
            result = ocr_pdf(
                f"{settings.knowledge_dir}/{document['path'].removeprefix('knowledge/')}",
                settings.ocr_languages,
            )
            document["pages"] = result["pages"]
            document["ocr_confidence"] = result["ocr_confidence"]
            document["needs_ocr"] = False
            document["ocr_applied"] = True

    chunks = chunk_documents(
        documents,
        max_tokens=settings.chunk_max_tokens,
        min_tokens=settings.chunk_min_tokens,
        overlap_tokens=settings.chunk_overlap_tokens,
    )
    embedder = Embedder.from_settings(settings)
    log(f"embedding {len(chunks)} chunks with {embedder.provider}/{embedder.model}")
    vectors = embedder.embed_documents([chunk["text"] for chunk in chunks])
    embedder.close()

    recreate_collection(client, settings)
    stored = upsert_chunks(client, settings, chunks, vectors)
    per_doc: dict[str, int] = {}
    for chunk in chunks:
        per_doc[chunk["doc_id"]] = per_doc.get(chunk["doc_id"], 0) + 1
    for doc_id, count in sorted(per_doc.items()):
        log(f"  {doc_id}: {count}")
    current = sum(1 for chunk in chunks if chunk["is_current"])
    log(f"stored {stored} chunks ({current} current)")
    return {
        "status": "ok",
        "documents": len(documents),
        "chunks": stored,
        "current_chunks": current,
        "embedder": embedder.provider,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest knowledge documents into Qdrant")
    parser.add_argument("--force", action="store_true", help="rebuild even if the index exists")
    args = parser.parse_args()
    run_ingest(force=args.force)


if __name__ == "__main__":
    main()
