import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from stack_sage.api.deps import CurrentUser, DB
from stack_sage.api.schemas.chat import ConversationCreateRequest, ConversationResponse
from stack_sage.db.models import Conversation

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(current_user: CurrentUser, db: DB) -> list[ConversationResponse]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == current_user.id, Conversation.kind == "chat")
        .order_by(Conversation.updated_at.desc())
    )
    conversations = result.scalars().all()
    return [
        ConversationResponse(
            id=str(c.id),
            thread_id=c.thread_id,
            title=c.title,
            created_at=c.created_at.isoformat(),
        )
        for c in conversations
    ]


@router.post("", response_model=ConversationResponse, status_code=201)
async def create_conversation(
    body: ConversationCreateRequest,
    current_user: CurrentUser,
    db: DB,
) -> ConversationResponse:
    convo = Conversation(user_id=current_user.id, title=body.title)
    db.add(convo)
    await db.flush()
    return ConversationResponse(
        id=str(convo.id),
        thread_id=convo.thread_id,
        title=convo.title,
        created_at=convo.created_at.isoformat(),
    )


@router.delete("/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: str,
    current_user: CurrentUser,
    db: DB,
) -> None:
    try:
        convo_uuid = uuid.UUID(conversation_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid conversation ID")

    result = await db.execute(
        select(Conversation).where(
            Conversation.id == convo_uuid,
            Conversation.user_id == current_user.id,
        )
    )
    convo = result.scalar_one_or_none()
    if convo is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    await db.delete(convo)
