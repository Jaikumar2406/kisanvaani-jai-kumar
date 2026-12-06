"""KisanVaani orchestrator entrypoint. Internal only; the gateway calls POST /run."""

from __future__ import annotations

import uuid

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .config import get_settings
from .graph import build_graph
from .intent import GeminiClient
from .knowledge_client import KnowledgeClient
from .safety import SafetyClient
from .vision_client import VisionClient
from .tools_client import ToolClient

app = FastAPI(title="KisanVaani Orchestrator", version="0.1.0")


class RunRequest(BaseModel):
    identity: dict
    input: dict = Field(default_factory=dict)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/run")
def run(body: RunRequest, authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="unauthenticated")
    token = authorization.split(" ", 1)[1].strip()

    settings = get_settings()
    tool_client = ToolClient(settings.data_service_url, token)
    knowledge_client = KnowledgeClient(settings.rag_service_url, token)
    intent_llm = (
        GeminiClient(settings.gemini_api_key, settings.gemini_model)
        if settings.gemini_api_key
        else None
    )
    safety_client = SafetyClient(settings.safety_service_url, token)
    vision_client = VisionClient(settings.vision_service_url, token)
    graph = build_graph(tool_client, knowledge_client, intent_llm, safety_client, vision_client)

    initial = {
        "request_id": uuid.uuid4().hex,
        "identity": body.identity,
        "jwt": token,
        "input": body.input,
        "language": body.identity.get("language") or "en",
        "intents": [],
        "slots": {},
        "plan": [],
        "results": [],
        "facts": [],
        "sources": [],
        "caveats": [],
        "trace": [],
        "rewrites": 0,
    }
    final = graph.invoke(initial)
    response = final["response"]
    # What this answer consumed, for the cost per question (P47).
    response["usage"] = {
        "embedding_queries": knowledge_client.calls,
        "embedding_chars": knowledge_client.query_chars,
        "llm_calls": intent_llm.calls if intent_llm else 0,
        "llm_prompt_chars": intent_llm.prompt_chars if intent_llm else 0,
        "photo_diagnose_calls": vision_client.diagnose_calls,
        "photo_input_tokens": vision_client.diagnose_input_tokens,
        "photo_output_tokens": vision_client.diagnose_output_tokens,
    }
    return response
