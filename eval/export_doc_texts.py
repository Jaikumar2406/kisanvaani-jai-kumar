"""Print the text of every pack document as JSON {file_name: text}, OCR included.

Run inside the rag-service container, which has Tesseract for the scanned 2025
circular:  docker compose exec -T rag-service python - < eval/export_doc_texts.py > eval/doc_texts.json
The ungrounded-number detector reads this file.
"""

import json
from datetime import date

from app.chunker import chunk_documents
from app.config import get_settings
from app.ocr import ocr_pdf
from app.parsers import parse_documents

settings = get_settings()
documents = parse_documents(settings.knowledge_dir, date.fromisoformat(settings.fixed_now[:10]))
for document in documents:
    if document.get("needs_ocr"):
        result = ocr_pdf(f"{settings.knowledge_dir}/{document['path'].removeprefix('knowledge/')}", settings.ocr_languages)
        document["pages"] = result["pages"]
        document["needs_ocr"] = False

texts: dict[str, str] = {}
for chunk in chunk_documents(documents):
    texts[chunk["file_name"]] = texts.get(chunk["file_name"], "") + "\n" + chunk["text"]
print(json.dumps(texts, ensure_ascii=False, indent=1))
