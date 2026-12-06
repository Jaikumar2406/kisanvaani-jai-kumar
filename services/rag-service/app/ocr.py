"""Tesseract OCR for the scanned subsidy circular.

The service installs English Tesseract; Hindi and Marathi packs are optional and
not needed by the current pack, which only has one scanned English document.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import fitz
import pytesseract
from PIL import Image
from pytesseract import Output


def is_available() -> bool:
    return shutil.which("tesseract") is not None


def _page_image(page: fitz.Page, dpi: int = 300) -> Image.Image:
    pixmap = page.get_pixmap(dpi=dpi)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def _text_and_confidence(data: dict) -> tuple[str, float | None]:
    lines: dict[tuple[int, int, int], list[str]] = {}
    confidences: list[float] = []
    for index, word in enumerate(data.get("text", [])):
        word = (word or "").strip()
        if not word:
            continue
        try:
            confidence = float(data["conf"][index])
        except (KeyError, TypeError, ValueError):
            confidence = -1.0
        key = (data["block_num"][index], data["par_num"][index], data["line_num"][index])
        lines.setdefault(key, []).append(word)
        if confidence >= 0:
            confidences.append(confidence)
    text = "\n".join(" ".join(words) for words in lines.values())
    average = round(sum(confidences) / len(confidences), 1) if confidences else None
    return text, average


def ocr_pdf(path: str | Path, languages: str = "eng", dpi: int = 300) -> dict:
    if not is_available():
        raise RuntimeError("tesseract_not_installed")
    pages: list[dict] = []
    confidences: list[float] = []
    with fitz.open(path) as document:
        for number, page in enumerate(document, start=1):
            image = _page_image(page, dpi=dpi)
            data = pytesseract.image_to_data(
                image, lang=languages, output_type=Output.DICT, config="--psm 6"
            )
            text, confidence = _text_and_confidence(data)
            pages.append({"page": number, "text": text, "ocr_confidence": confidence})
            if confidence is not None:
                confidences.append(confidence)
    average = round(sum(confidences) / len(confidences), 1) if confidences else None
    return {"pages": pages, "ocr_confidence": average}
