"""
SSE event payloads and chat request/response schemas.
"""
import uuid
from typing import Literal

from pydantic import BaseModel, Field


# ── Request ───────────────────────────────────────────────────────────────────
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None  # UUID string; None = create new


# ── SSE event payloads ────────────────────────────────────────────────────────
class AgentStartedEvent(BaseModel):
    event: Literal["agent_started"] = "agent_started"
    agent: str


class TokenEvent(BaseModel):
    event: Literal["token"] = "token"
    content: str


class ClarificationEvent(BaseModel):
    event: Literal["clarification"] = "clarification"
    question: str
    conversation_id: str


class DoneEvent(BaseModel):
    event: Literal["done"] = "done"
    conversation_id: str
    thread_id: str


class ErrorEvent(BaseModel):
    event: Literal["error"] = "error"
    message: str


# ── Conversation CRUD ─────────────────────────────────────────────────────────
class ConversationResponse(BaseModel):
    id: str
    thread_id: str
    title: str | None
    created_at: str

    model_config = {"from_attributes": True}


class ConversationCreateRequest(BaseModel):
    title: str | None = None
