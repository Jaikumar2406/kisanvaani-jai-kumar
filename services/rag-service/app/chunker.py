"""Split document text into labelled, overlapping chunks.

Chunks keep their section and page so every search hit can be cited. Tokens are
estimated from words (about 1.3 tokens per word); the limits are starting values.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from pathlib import Path

HEADING = re.compile(r"^\d+(?:\.\d+)*\.?\s+\S")
SENTENCE = re.compile(r"(?<=[.!?।])\s+")
POINT_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    text = text.replace("\u00a0", " ").replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    return "\n".join(lines)


def tokens(text: str) -> int:
    return max(1, round(len(text.split()) * 1.3))


def _is_heading(line: str) -> bool:
    if line.startswith("#"):
        return True
    if len(line) > 70 or line.endswith((".", ",", ";", ":")):
        return False
    return bool(HEADING.match(line)) and len(line.split()) <= 8


def _heading_text(line: str) -> str:
    return line.lstrip("#").strip()


def _split_long(text: str, max_tokens: int) -> list[str]:
    if tokens(text) <= max_tokens:
        return [text]
    pieces: list[str] = []
    current = ""
    for sentence in SENTENCE.split(text):
        candidate = f"{current} {sentence}".strip()
        if current and tokens(candidate) > max_tokens:
            pieces.append(current)
            current = sentence
        else:
            current = candidate
    if current:
        pieces.append(current)
    return pieces


def _blocks(pages: list[dict], default_section: str) -> list[dict]:
    blocks: list[dict] = []
    section = default_section
    for page in pages:
        page_number = int(page.get("page") or 1)
        paragraph: list[str] = []

        def flush() -> None:
            nonlocal paragraph
            if paragraph:
                blocks.append(
                    {"page": page_number, "section": section, "text": "\n".join(paragraph)}
                )
                paragraph = []

        for raw_line in normalise(page.get("text", "")).split("\n"):
            line = raw_line.strip()
            if not line:
                flush()
                continue
            if _is_heading(line):
                flush()
                section = _heading_text(line) or section
                # Keep the heading in the text too: a quoted passage then carries its
                # section name ("1. Pink bollworm"), which the answer cites.
                paragraph.append(_heading_text(line))
                continue
            if " | " in line:
                flush()
                blocks.append({"page": page_number, "section": section, "text": line})
                continue
            paragraph.append(line)
        flush()
    return [block for block in blocks if block["text"].strip()]


def chunk_document(
    document: dict,
    max_tokens: int = 450,
    min_tokens: int = 150,
    overlap_tokens: int = 60,
) -> list[dict]:
    source_blocks = _blocks(document.get("pages", []), document.get("title", "Document"))
    chunks: list[dict] = []
    current: list[dict] = []
    current_tokens = 0

    def emit() -> None:
        nonlocal current, current_tokens
        if not current:
            return
        body = "\n".join(block["text"] for block in current)
        if body.strip():
            section = current[0]["section"]
            index = len(chunks)
            chunks.append(
                {
                    "id": str(uuid.uuid5(POINT_NAMESPACE, f"{document['doc_id']}:{index}")),
                    "doc_id": document["doc_id"],
                    "doc_path": document["path"],
                    "file_name": document["file_name"],
                    "title": document["title"],
                    "section": section,
                    "page": current[0]["page"],
                    "language": document["language"],
                    "domains": document["domains"],
                    "crop": document.get("crop", ""),
                    "state": document.get("state", ""),
                    "version": document["version"],
                    "effective_from": document["effective_from"],
                    "is_current": document["is_current"],
                    "chunk_index": index,
                    "text": body,
                    "token_estimate": tokens(body),
                }
            )
        tail = current[-1]["text"]
        overlap = " ".join(SENTENCE.split(tail)[-2:]) if overlap_tokens else ""
        current = [{"page": current[-1]["page"], "section": current[-1]["section"], "text": overlap}] if overlap else []
        current_tokens = tokens(overlap) if overlap else 0

    for block in source_blocks:
        for piece in _split_long(block["text"], max_tokens):
            size = tokens(piece)
            if current and current_tokens + size > max_tokens and current_tokens >= min_tokens:
                emit()
            item = {"page": block["page"], "section": block["section"], "text": piece}
            current.append(item)
            current_tokens += size

    if current:
        body = "\n".join(block["text"] for block in current)
        if body.strip():
            section = current[0]["section"]
            index = len(chunks)
            chunks.append(
                {
                    "id": str(uuid.uuid5(POINT_NAMESPACE, f"{document['doc_id']}:{index}")),
                    "doc_id": document["doc_id"],
                    "doc_path": document["path"],
                    "file_name": document["file_name"],
                    "title": document["title"],
                    "section": section,
                    "page": current[0]["page"],
                    "language": document["language"],
                    "domains": document["domains"],
                    "crop": document.get("crop", ""),
                    "state": document.get("state", ""),
                    "version": document["version"],
                    "effective_from": document["effective_from"],
                    "is_current": document["is_current"],
                    "chunk_index": index,
                    "text": body,
                    "token_estimate": tokens(body),
                }
            )
    return chunks


def chunk_documents(documents: list[dict], **kwargs) -> list[dict]:
    chunks: list[dict] = []
    for document in documents:
        chunks.extend(chunk_document(document, **kwargs))
    return chunks


def citation(chunk: dict) -> str:
    page = chunk.get("page") or 1
    title = chunk.get("title") or "Document"
    section = chunk.get("section") or ""
    if section and section != title:
        return f"{title}, {section} (page {page})"
    return f"{title} (page {page})"


def file_name(path: str) -> str:
    return Path(path).name
