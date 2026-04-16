"""
AsyncPostgresSaver factory.

LangGraph uses the checkpointer to persist conversation state between turns.
The thread_id (stored in our conversations table) is the key.

The checkpointer holds a live psycopg connection pool. It must be entered as
an async context manager once at app startup and exited at shutdown — do NOT
use get_checkpointer() before init_checkpointer() has been called.
"""
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from stack_sage.config import get_settings

_checkpointer: AsyncPostgresSaver | None = None


def get_checkpointer() -> AsyncPostgresSaver:
    """Return the singleton checkpointer. Must be called after init_checkpointer()."""
    if _checkpointer is None:
        raise RuntimeError("Checkpointer not initialised — call init_checkpointer() first")
    return _checkpointer


@asynccontextmanager
async def init_checkpointer() -> AsyncGenerator[AsyncPostgresSaver, None]:
    """
    Async context manager for app lifespan use.

    Usage in FastAPI lifespan:
        async with init_checkpointer() as checkpointer:
            app.state.graph = await build_graph(checkpointer)
            yield
    """
    global _checkpointer
    settings = get_settings()
    dsn = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
    async with AsyncPostgresSaver.from_conn_string(dsn) as saver:
        await saver.setup()
        _checkpointer = saver
        yield saver
    _checkpointer = None
