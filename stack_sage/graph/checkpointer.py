"""
AsyncPostgresSaver factory.

LangGraph uses the checkpointer to persist conversation state between turns.
The thread_id (stored in our conversations table) is the key.
"""
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from stack_sage.config import get_settings

_checkpointer: AsyncPostgresSaver | None = None


async def get_checkpointer() -> AsyncPostgresSaver:
    """
    Return a singleton AsyncPostgresSaver.
    Must be called after the app starts (not at import time) so the DB is ready.
    Caller is responsible for calling .setup() once on first use.
    """
    global _checkpointer
    if _checkpointer is None:
        settings = get_settings()
        # AsyncPostgresSaver expects a plain asyncpg DSN (no +asyncpg driver prefix)
        dsn = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        _checkpointer = await AsyncPostgresSaver.from_conn_string(dsn)
        await _checkpointer.setup()
    return _checkpointer
