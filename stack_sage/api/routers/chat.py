"""
POST /chat/stream — SSE streaming chat endpoint.

Flow:
1. Validate JWT → resolve or create Conversation row → get thread_id
2. Feed message into graph.astream_events()
3. Emit SSE events: tool_use, token, done, error
"""
import json
import traceback
import uuid
from collections.abc import AsyncGenerator

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage
from sqlalchemy import select

from stack_sage.api.deps import CurrentUser, DB
from stack_sage.api.schemas.chat import (
    ChatRequest,
    DoneEvent,
    ErrorEvent,
    TokenEvent,
    ToolUseEvent,
)
from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.models import Conversation
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


def _sse(event: str, data: dict) -> str:
    """Format a single SSE frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def _stream_graph(
    graph,
    state: StackSageState,
    thread_id: str,
    conversation_id: str,
) -> AsyncGenerator[str, None]:
    """
    Async generator that drives the graph and yields SSE-formatted strings.

    Event taxonomy:
    - tool_use  : emitted when the agent calls a tool (name provided)
    - token     : each streamed token from the agent's final response
    - done      : graph reached END
    - error     : unhandled exception
    """
    config = {"configurable": {"thread_id": thread_id}}

    try:
        async for event in graph.astream_events(state, config=config, version="v2"):
            kind = event.get("event")
            name = event.get("name", "")

            # Tool call started — emit tool_use with the tool name
            if kind == "on_tool_start":
                tool_name = name or event.get("data", {}).get("input", {}).get("name", "")
                yield _sse("tool_use", ToolUseEvent(tool=tool_name).model_dump())

            # Token from the agent's LLM call (only the stack_sage_agent node)
            elif kind == "on_chat_model_stream" and event.get("metadata", {}).get("langgraph_node") == "stack_sage_agent":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    # Only emit tokens when there are no pending tool calls
                    # (intermediate LLM responses that decide to call tools should
                    # not produce visible tokens — only the final text response should)
                    if not getattr(chunk, "tool_call_chunks", None):
                        yield _sse("token", TokenEvent(content=chunk.content).model_dump())

            # Graph finished
            elif kind == "on_chain_end" and name == "LangGraph":
                yield _sse(
                    "done",
                    DoneEvent(
                        conversation_id=conversation_id,
                        thread_id=thread_id,
                    ).model_dump(),
                )

    except Exception as exc:
        tb = traceback.format_exc()
        logger.error("stream_graph: unhandled error", error=str(exc), exc_info=True)
        settings = get_settings()
        detail = (
            f"{type(exc).__name__}: {exc}\n\n{tb}"
            if settings.ENVIRONMENT == "development"
            else "An internal error occurred."
        )
        yield _sse("error", ErrorEvent(message=detail).model_dump())


@router.post("/stream")
async def chat_stream(
    body: ChatRequest,
    request: Request,
    current_user: CurrentUser,
    db: DB,
) -> StreamingResponse:
    graph = request.app.state.graph

    # Resolve or create conversation
    if body.conversation_id:
        try:
            convo_uuid = uuid.UUID(body.conversation_id)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid conversation_id")

        result = await db.execute(
            select(Conversation).where(
                Conversation.id == convo_uuid,
                Conversation.user_id == current_user.id,
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
    else:
        conversation = Conversation(user_id=current_user.id)
        db.add(conversation)
        await db.flush()

    thread_id = conversation.thread_id
    conversation_id = str(conversation.id)

    state: StackSageState = {
        "messages": [HumanMessage(content=body.message)],
        "user_id": str(current_user.id),
        "thread_id": thread_id,
        "user_profile": None,
        "active_format": None,
        "active_deck": None,
        "available_decks": [],
    }

    logger.info(
        "chat_stream: starting",
        user_id=str(current_user.id),
        thread_id=thread_id,
        conversation_id=conversation_id,
    )

    return StreamingResponse(
        _stream_graph(graph, state, thread_id, conversation_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
