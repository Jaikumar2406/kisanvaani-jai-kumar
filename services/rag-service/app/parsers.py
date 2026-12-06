"""Read the knowledge pack: manifest metadata plus the text of each document.

PDFs use PyMuPDF because pdfplumber turns Devanagari and Marathi glyphs into
``(cid:...)`` tokens on these files. A PDF with no text layer is flagged for OCR.
"""

from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

import docx
import fitz
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
HEADING_STYLE = re.compile(r"^heading\s*(\d)$", re.IGNORECASE)


def read_manifest(knowledge_dir: str | Path) -> list[dict]:
    path = Path(knowledge_dir) / "manifest.csv"
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _front_matter(text: str) -> tuple[dict, str]:
    match = FRONT_MATTER.match(text)
    if not match:
        return {}, text
    meta: dict = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"')
    return meta, text[match.end() :]


def _parse_markdown(path: Path) -> tuple[dict, list[dict], list[str]]:
    meta, body = _front_matter(path.read_text(encoding="utf-8"))
    return meta, [{"page": 1, "text": body}], []


def _docx_blocks(document: docx.Document):
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, document)
        elif child.tag == qn("w:tbl"):
            yield Table(child, document)


def _parse_docx(path: Path) -> tuple[dict, list[dict], list[str]]:
    document = docx.Document(path)
    lines: list[str] = []
    for block in _docx_blocks(document):
        if isinstance(block, Table):
            for row in block.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    lines.append(" | ".join(cells))
            continue
        text = block.text.strip()
        if not text:
            continue
        match = HEADING_STYLE.match(block.style.name or "")
        if match:
            lines.append("#" * int(match.group(1)) + " " + text)
        else:
            lines.append(text)
    return {}, [{"page": 1, "text": "\n".join(lines)}], []


def _parse_pdf(path: Path) -> tuple[dict, list[dict], list[str]]:
    pages: list[dict] = []
    warnings: list[str] = []
    with fitz.open(path) as document:
        for number, page in enumerate(document, start=1):
            text = page.get_text() or ""
            pages.append({"page": number, "text": text})
    if not any(page["text"].strip() for page in pages):
        warnings.append("no_extractable_text")
    return {}, pages, warnings


def _parse(path: Path) -> tuple[dict, list[dict], list[str]]:
    suffix = path.suffix.lower()
    if suffix == ".md":
        return _parse_markdown(path)
    if suffix == ".docx":
        return _parse_docx(path)
    if suffix == ".pdf":
        return _parse_pdf(path)
    raise ValueError(f"unsupported document format: {path.suffix}")


def _doc_domains(value: str) -> list[str]:
    return [part.strip() for part in (value or "").split("|") if part.strip()]


def parse_documents(knowledge_dir: str | Path, fixed_date: date) -> list[dict]:
    root = Path(knowledge_dir)
    documents: list[dict] = []
    for row in read_manifest(root):
        relative = row["path"].removeprefix("knowledge/")
        path = root / relative
        file_meta, pages, warnings = _parse(path)
        conflicts = []
        for key in ("title", "language", "domain", "version", "effective_from"):
            if key in file_meta and row.get(key) and file_meta[key] != row[key]:
                conflicts.append(f"{key}: manifest={row[key]!r} file={file_meta[key]!r}")
        merged = {**row, **{k: v for k, v in file_meta.items() if k not in row or not row.get(k)}}
        effective = date.fromisoformat(str(merged["effective_from"])[:10])
        is_current = not str(merged.get("superseded_by", "")).strip() and effective <= fixed_date
        documents.append(
            {
                "doc_id": merged["doc_id"],
                "path": row["path"],
                "file_name": path.name,
                "title": merged["title"],
                "format": merged["format"],
                "language": merged["language"],
                "domain": merged["domain"],
                "domains": _doc_domains(merged["domain"]),
                "state": merged.get("state", ""),
                "crop": merged.get("crop", ""),
                "version": int(merged.get("version") or 1),
                "effective_from": merged["effective_from"],
                "supersedes": merged.get("supersedes", ""),
                "superseded_by": merged.get("superseded_by", ""),
                "publisher": merged.get("publisher", ""),
                "is_current": is_current,
                "pages": pages,
                "needs_ocr": "no_extractable_text" in warnings,
                "ocr_confidence": None,
                "conflicts": conflicts,
            }
        )
    return documents
