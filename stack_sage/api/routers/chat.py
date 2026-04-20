"""
POST /chat/stream — SSE streaming chat endpoint.

Flow:
1. Validate JWT → resolve or create Conversation row → get thread_id
2. Feed message into graph.astream_events()
3. Emit SSE events: tool_use, token, done, error
"""
import json
import re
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
    DetailEvent,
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


_ANSWER_KEY_RE = re.compile(r'"answer"\s*:\s*"')
_ESCAPE_MAP = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f"}


class _AnswerStreamer:
    """
    Incrementally parses streamed JSON from the response_formatter node and
    yields only the decoded bytes of the `answer` field value. Handles JSON
    string escapes, including \\uXXXX. Additional data after the answer
    string closes is ignored — citations/reasoning are delivered separately
    via the final on_chain_end payload.
    """
    def __init__(self) -> None:
        self._buf = ""
        self._pos = 0
        self._state = "search_key"  # search_key | in_string | done

    def feed(self, chunk: str) -> str:
        if self._state == "done" or not chunk:
            return ""
        self._buf += chunk
        out: list[str] = []

        if self._state == "search_key":
            m = _ANSWER_KEY_RE.search(self._buf, self._pos)
            if not m:
                return ""
            self._pos = m.end()
            self._state = "in_string"

        i = self._pos
        n = len(self._buf)
        while i < n:
            ch = self._buf[i]
            if ch == "\\":
                if i + 1 >= n:
                    break  # wait for rest of escape
                nxt = self._buf[i + 1]
                if nxt == "u":
                    if i + 5 >= n:
                        break
                    try:
                        out.append(chr(int(self._buf[i + 2:i + 6], 16)))
                    except ValueError:
                        out.append(self._buf[i:i + 6])
                    i += 6
                    continue
                out.append(_ESCAPE_MAP.get(nxt, nxt))
                i += 2
                continue
            if ch == '"':
                self._state = "done"
                self._pos = i + 1
                return "".join(out)
            out.append(ch)
            i += 1

        self._pos = i
        return "".join(out)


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
    answer_streamer = _AnswerStreamer()
    detail_sent = False

    try:
        async for event in graph.astream_events(state, config=config, version="v2"):
            kind = event.get("event")
            name = event.get("name", "")
            node = event.get("metadata", {}).get("langgraph_node")

            # Tool call started — emit tool_use with the tool name
            if kind == "on_tool_start":
                tool_name = name or event.get("data", {}).get("input", {}).get("name", "")
                yield _sse("tool_use", ToolUseEvent(tool=tool_name).model_dump())

            # Stream the formatter's JSON output, emitting only decoded `answer` bytes.
            # Agent tokens are intentionally suppressed — only the formatter's user-
            # facing answer is shown live.
            elif kind == "on_chat_model_stream" and node == "response_formatter":
                chunk = event.get("data", {}).get("chunk")
                raw = getattr(chunk, "content", "") if chunk is not None else ""
                if raw:
                    delta = answer_streamer.feed(raw)
                    if delta:
                        yield _sse("token", TokenEvent(content=delta).model_dump())

            # Formatter node finished — emit detail payload with citations + reasoning.
            # Filter by event `name` (node boundary), NOT metadata.langgraph_node —
            # the latter also matches inner runnables (e.g. the structured-output
            # parser, whose output is a Pydantic ChatResponse, not the node dict).
            elif kind == "on_chain_end" and name == "response_formatter" and not detail_sent:
                output = event.get("data", {}).get("output") or {}
                formatted = output.get("formatted_response") or {}
                citations = formatted.get("citations") or []
                reasoning = formatted.get("reasoning") or ""
                # Safety net: if streaming extraction missed the answer (e.g. retry),
                # fall back to the parsed answer from state.
                if not answer_streamer._buf and formatted.get("answer"):
                    yield _sse(
                        "token",
                        TokenEvent(content=formatted["answer"]).model_dump(),
                    )
                yield _sse(
                    "detail",
                    DetailEvent(citations=citations, reasoning=reasoning).model_dump(),
                )
                detail_sent = True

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
