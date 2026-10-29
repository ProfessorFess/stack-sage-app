"""
Rules judge API.

POST /judge/ask                      SSE: meta → stage* → ruling → done (or error)
GET  /judge/conversations            the user's judge conversations, newest first
GET  /judge/conversations/{id}       the messages of one conversation, with stored rulings
GET  /judge/rules/{number}           text of one Comprehensive Rules entry (for citation chips)

Writes happen in their own session inside the stream, because a streamed response
outlives the request-scoped session from the `DB` dependency.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select

from stack_sage.api.deps import DB, CurrentUser
from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.models import Conversation, JudgeFeedback, JudgeMessage
from stack_sage.db.session import get_session_factory
from stack_sage.judge.cr import get_cr
from stack_sage.judge.pipeline import Judge, JudgeUnavailable

logger = get_logger(__name__)
router = APIRouter(prefix="/judge", tags=["judge"])

HISTORY_TURNS = 6


class AskRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=4000)
    conversation_id: str | None = None


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _uuid(value: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid conversation id")


def _history_text(msg: JudgeMessage) -> str:
    if msg.role != "assistant" or not msg.payload:
        return msg.content
    p = msg.payload
    if p.get("needs_clarification"):
        return p.get("clarifying_question") or msg.content
    return f"{p.get('ruling', '')}\n{p.get('explanation', '')}".strip()


async def _run(user_id: uuid.UUID, body: AskRequest) -> AsyncGenerator[str, None]:
    factory = get_session_factory()
    try:
        # conversation + history
        async with factory() as s:
            if body.conversation_id:
                convo = (
                    await s.execute(
                        select(Conversation).where(
                            Conversation.id == _uuid(body.conversation_id),
                            Conversation.user_id == user_id,
                        )
                    )
                ).scalar_one_or_none()
                if convo is None:
                    yield _sse("error", {"message": "Conversation not found."})
                    return
            else:
                convo = Conversation(user_id=user_id, kind="judge", title=body.message.strip()[:80])
                s.add(convo)
                await s.flush()
            convo_id = convo.id
            rows = (
                await s.execute(
                    select(JudgeMessage)
                    .where(JudgeMessage.conversation_id == convo_id)
                    .order_by(JudgeMessage.created_at.desc())
                    .limit(HISTORY_TURNS)
                )
            ).scalars().all()
            history = [{"role": m.role, "content": _history_text(m)} for m in reversed(rows)]
            s.add(JudgeMessage(conversation_id=convo_id, role="user", content=body.message))
            await s.commit()

        yield _sse("meta", {"conversation_id": str(convo_id)})

        # run the judge, forwarding progress stages as they happen
        queue: asyncio.Queue = asyncio.Queue()

        async def on_stage(name: str, data: dict) -> None:
            await queue.put(("stage", {"stage": name, **data}))

        judge = await Judge.shared()
        task = asyncio.create_task(judge.answer(body.message, history, on_stage=on_stage))
        while not task.done() or not queue.empty():
            try:
                kind, data = await asyncio.wait_for(queue.get(), timeout=0.25)
                yield _sse(kind, data)
            except asyncio.TimeoutError:
                continue
        result = task.result()

        payload = result.to_dict()
        trace = payload.pop("trace", {})
        payload["meta"] = {
            "model": trace.get("model"),
            "timing_s": trace.get("timing_s"),
            "rules_considered": trace.get("retrieved"),
        }
        content = result.clarifying_question if result.needs_clarification else result.ruling
        async with factory() as s:
            msg = JudgeMessage(conversation_id=convo_id, role="assistant", content=content, payload=payload)
            s.add(msg)
            await s.flush()
            message_id = str(msg.id)
            convo = await s.get(Conversation, convo_id)
            if convo is not None:
                convo.title = convo.title or body.message.strip()[:80]
                convo.updated_at = datetime.now(timezone.utc)
            await s.commit()

        yield _sse("ruling", {**payload, "message_id": message_id})
        yield _sse("done", {"conversation_id": str(convo_id)})
    except JudgeUnavailable as exc:
        logger.warning("judge: unavailable", error=str(exc))
        yield _sse("error", {"message": "The judge couldn't settle that one. Please try asking again."})
    except Exception as exc:
        logger.error("judge: unhandled error", error=str(exc), exc_info=True)
        detail = f"{type(exc).__name__}: {exc}" if get_settings().ENVIRONMENT == "development" else ""
        yield _sse("error", {"message": "Something went wrong while answering. " + detail})


@router.post("/ask")
async def ask(body: AskRequest, current_user: CurrentUser) -> StreamingResponse:
    return StreamingResponse(
        _run(current_user.id, body),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/conversations")
async def list_conversations(current_user: CurrentUser, db: DB) -> list[dict]:
    rows = (
        await db.execute(
            select(Conversation)
            .where(Conversation.user_id == current_user.id, Conversation.kind == "judge")
            .order_by(Conversation.updated_at.desc())
            .limit(100)
        )
    ).scalars().all()
    return [
        {"id": str(c.id), "title": c.title, "updated_at": c.updated_at.isoformat()} for c in rows
    ]


@router.get("/conversations/{conversation_id}")
async def get_conversation(conversation_id: str, current_user: CurrentUser, db: DB) -> dict:
    convo = (
        await db.execute(
            select(Conversation).where(
                Conversation.id == _uuid(conversation_id), Conversation.user_id == current_user.id
            )
        )
    ).scalar_one_or_none()
    if convo is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = (
        await db.execute(
            select(JudgeMessage)
            .where(JudgeMessage.conversation_id == convo.id)
            .order_by(JudgeMessage.created_at.asc())
        )
    ).scalars().all()
    return {
        "id": str(convo.id),
        "title": convo.title,
        "messages": [
            {
                "id": str(m.id),
                "role": m.role,
                "content": m.content,
                "ruling": {**m.payload, "message_id": str(m.id)} if m.payload else None,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }


class FeedbackRequest(BaseModel):
    message_id: str
    note: str = Field("", max_length=2000)


@router.post("/feedback", status_code=201)
async def report_ruling(body: FeedbackRequest, current_user: CurrentUser, db: DB) -> dict:
    """Record that a ruling looks wrong, with a snapshot of the question and the ruling."""
    msg_id = _uuid(body.message_id)
    msg = (
        await db.execute(
            select(JudgeMessage)
            .join(Conversation, Conversation.id == JudgeMessage.conversation_id)
            .where(JudgeMessage.id == msg_id, Conversation.user_id == current_user.id, JudgeMessage.role == "assistant")
        )
    ).scalar_one_or_none()
    if msg is None:
        raise HTTPException(status_code=404, detail="Ruling not found")
    question = (
        await db.execute(
            select(JudgeMessage.content)
            .where(
                JudgeMessage.conversation_id == msg.conversation_id,
                JudgeMessage.role == "user",
                JudgeMessage.created_at <= msg.created_at,
            )
            .order_by(JudgeMessage.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    fb = JudgeFeedback(
        message_id=msg.id, user_id=current_user.id, question=question or "", ruling=msg.payload or {}, note=body.note.strip()
    )
    db.add(fb)
    await db.flush()
    logger.info("judge: ruling reported", feedback_id=str(fb.id))
    return {"id": str(fb.id)}


@router.get("/rules/{number}")
async def get_rule(number: str) -> dict:
    cr = get_cr()
    n = cr.normalize(number)
    if not cr.exists(n):
        raise HTTPException(status_code=404, detail=f"Rule {number} not found")
    rule = cr.get(n)
    return {
        "rule": n,
        "title": cr.title(n),
        "text": rule.full if rule else cr.format(n),
        "subrules": [{"rule": c, "text": cr.rules[c].full} for c in cr.children(n)[:20]],
        "effective_date": cr.effective_date,
    }
