"""KisanVaani safety-service (internal). The orchestrator calls both gates.

POST /check/input   the question, before any agent runs
POST /check/output  the draft answer with its facts, sources and agent results

Both require the caller's JWT. If the reference tables cannot be loaded the
request fails with 503, and the orchestrator fails closed (no answer released).
"""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from common.models import Verdict

from .checks import check_input, check_output
from .deps import get_claims
from .messages import LANGUAGES, TEMPLATES
from .reference import load_reference

app = FastAPI(title="KisanVaani Safety Service", version="0.1.0")


class InputCheck(BaseModel):
    text: str = ""
    language: str = "en"
    intents: list[str] = Field(default_factory=list)
    slots: dict = Field(default_factory=dict)


class OutputCheck(BaseModel):
    question: str = ""
    draft: str = ""
    language: str = "en"
    intents: list[str] = Field(default_factory=list)
    slots: dict = Field(default_factory=dict)
    facts: list[dict] = Field(default_factory=list)
    sources: list[dict] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    results: list[dict] = Field(default_factory=list)
    needs_info: list[str] = Field(default_factory=list)
    confidence: float | None = None


def _reference(claims: dict):
    try:
        return load_reference(claims["token"])
    except Exception as exc:  # noqa: BLE001 - any failure means we cannot judge safely
        raise HTTPException(status_code=503, detail="safety_reference_unavailable") from exc


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "languages": list(LANGUAGES), "message_keys": len(TEMPLATES)}


@app.post("/check/input", response_model=Verdict)
def check_input_route(body: InputCheck, claims: dict = Depends(get_claims)) -> Verdict:
    return check_input(body.text, body.language, body.intents, body.slots, claims, _reference(claims))


@app.post("/check/output", response_model=Verdict)
def check_output_route(body: OutputCheck, claims: dict = Depends(get_claims)) -> Verdict:
    return check_output(body.model_dump(), claims, _reference(claims))
