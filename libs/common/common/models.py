"""Shared pydantic contracts.

These mirror docs/LLD.md section 2. Every service imports these so request and
response shapes stay identical across the gateway, orchestrator and tools.

Rule of thumb: facts carry the numbers; the LLM only phrases them.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["farmer", "field_officer", "expert", "admin"]

ToolStatus = Literal["ok", "empty", "not_listed", "no_knowledge", "error"]

VerdictKind = Literal["PASS", "REWRITE", "BLOCK", "ESCALATE"]

VerdictAction = Literal["block", "refuse", "refer", "decline"]


class Identity(BaseModel):
    """Who is asking. Comes only from the verified login token, never from the LLM."""

    user_id: str
    role: Role
    district: str | None = None
    language: str | None = None


class Source(BaseModel):
    """Where a fact came from. ``file`` is always the data-pack file name."""

    type: Literal["table", "feed", "doc"]
    name: str
    file: str
    as_of: str | None = None
    section: str | None = None
    page: int | None = None
    doc_id: str | None = None


class Fact(BaseModel):
    """A single cited fact. ``source_ids`` index into the accompanying sources list."""

    key: str
    value: float | int | str
    unit: str | None = None
    source_ids: list[int] = Field(default_factory=list)


class ToolResult(BaseModel):
    """What a data tool returns to an agent."""

    facts: list[Fact] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    status: ToolStatus = "ok"


class Verdict(BaseModel):
    """The safety service's decision about a question or a draft answer."""

    verdict: VerdictKind
    rule_id: str | None = None
    action: VerdictAction | None = None
    message_key: str | None = None
    details: dict = Field(default_factory=dict)
