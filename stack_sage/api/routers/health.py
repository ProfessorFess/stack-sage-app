import traceback

from fastapi import APIRouter, Request
from sqlalchemy import text

from stack_sage.db.session import get_engine

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    engine = get_engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {exc}"

    return {"status": "ok", "db": db_status}


@router.get("/debug/graph-test")
async def debug_graph_test(request: Request) -> dict:
    """
    Dev-only: run the graph via astream_events (same codepath as /chat/stream)
    so we can pinpoint exactly which step fails in the HTTP context.
    """
    from langchain_core.messages import HumanMessage

    graph = request.app.state.graph
    thread_id = "debug-graph-test-thread-000"
    state = {
        "messages": [HumanMessage(content="What does Lightning Bolt do?")],
        "user_id": "00000000-0000-0000-0000-000000000001",
        "thread_id": thread_id,
        "user_profile": None,
        "active_format": None,
        "active_deck": None,
        "route_targets": [],
        "agent_outputs": [],
        "clarification_q": None,
        "is_clarifying": False,
    }
    config = {"configurable": {"thread_id": thread_id}}

    events_seen: list[str] = []
    last_error: str | None = None

    try:
        async for event in graph.astream_events(state, config=config, version="v2"):
            kind = event.get("event", "")
            name = event.get("name", "")
            events_seen.append(f"{kind}:{name}")
            # Truncate to avoid huge response
            if len(events_seen) > 200:
                events_seen.append("... truncated")
                break
        return {"status": "ok", "event_count": len(events_seen), "events": events_seen[-30:]}
    except Exception as exc:
        return {
            "status": "error",
            "error": str(exc),
            "traceback": traceback.format_exc(),
            "events_before_error": events_seen[-20:],
        }
