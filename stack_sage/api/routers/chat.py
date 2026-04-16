"""
POST /chat/stream — SSE streaming chat endpoint.

Flow:
1. Validate JWT → resolve or create Conversation row → get thread_id
2. Feed message into graph.astream_events()
3. Emit SSE events: agent_started, token, clarification, done, error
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
    AgentStartedEvent,
    ChatRequest,
    ClarificationEvent,
    DoneEvent,
    ErrorEvent,
    TokenEvent,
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
    - agent_started : emitted when a sub-agent node begins
    - token         : each streamed token from response_assembler
    - clarification : graph suspended, question returned to user
    - done          : graph reached END
    - error         : unhandled exception
    """
    config = {"configurable": {"thread_id": thread_id}}
    agent_node_names = {
        "card_search_agent", "rules_judge_agent",
        "meta_analysis_agent", "deck_builder_agent",
    }

    try:
        async for event in graph.astream_events(state, config=config, version="v2"):
            kind = event.get("event")
            name = event.get("name", "")

            # Sub-agent started
            if kind == "on_chain_start" and name in agent_node_names:
                agent_label = name.replace("_agent", "").replace("_", " ")
                yield _sse("agent_started", AgentStartedEvent(agent=agent_label).model_dump())

            # Token from response_assembler LLM call
            # Use metadata["langgraph_node"] — not event tags — to identify the source node
            elif kind == "on_chat_model_stream" and event.get("metadata", {}).get("langgraph_node") == "response_assembler":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    yield _sse("token", TokenEvent(content=chunk.content).model_dump())

            # Graph finished
            elif kind == "on_chain_end" and name == "LangGraph":
                output = event.get("data", {}).get("output", {})
                # Check if clarification was triggered
                if output.get("is_clarifying") and output.get("clarification_q"):
                    yield _sse(
                        "clarification",
                        ClarificationEvent(
                            question=output["clarification_q"],
                            conversation_id=conversation_id,
                        ).model_dump(),
                    )
                else:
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
        # In development expose the real exception so it shows in the frontend
        detail = f"{type(exc).__name__}: {exc}\n\n{tb}" if settings.ENVIRONMENT == "development" else "An internal error occurred."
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
        # Auto-create a new conversation
        conversation = Conversation(user_id=current_user.id)
        db.add(conversation)
        await db.flush()

    thread_id = conversation.thread_id
    conversation_id = str(conversation.id)

    # Build the initial state update (graph will merge with checkpointed state)
    state: StackSageState = {
        "messages": [HumanMessage(content=body.message)],
        "user_id": str(current_user.id),
        "thread_id": thread_id,
        "user_profile": None,       # populated by profile_loader
        "active_format": None,
        "active_deck": None,
        "route_targets": [],
        "agent_outputs": [],
        "clarification_q": None,
        "is_clarifying": False,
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
            "X-Accel-Buffering": "no",   # Disable nginx buffering
        },
    )
