"""
pytest fixtures — async DB session, test app client, test user.
"""
import asyncio
import uuid
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock

import pytest
import sqlalchemy as sa
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from stack_sage.api.app import app
from stack_sage.api.deps import get_current_user, get_db
from stack_sage.config import get_settings
from stack_sage.core.security import create_access_token, hash_password
from stack_sage.db.models import Base, User, UserPreferences


def pytest_collection_modifyitems(items):
    """Run every async test on the session event loop.

    The engine and sessions are session-scoped fixtures, so tests must share their
    loop; with per-test loops asyncpg fails with "attached to a different loop".
    """
    session_marker = pytest.mark.asyncio(loop_scope="session")
    for item in items:
        if pytest_asyncio.is_async_test(item):
            item.add_marker(session_marker, append=False)


@pytest_asyncio.fixture(scope="session")
async def test_engine():
    settings = get_settings()
    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_engine) -> AsyncGenerator[AsyncSession, None]:
    factory = async_sessionmaker(test_engine, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    user = User(
        email=f"test-{uuid.uuid4().hex[:8]}@example.com",
        hashed_password=hash_password("testpassword"),
    )
    db_session.add(user)
    await db_session.flush()
    prefs = UserPreferences(user_id=user.id)
    db_session.add(prefs)
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def test_token(test_user: User) -> str:
    return create_access_token(str(test_user.id))


@pytest_asyncio.fixture
async def async_client(test_user: User, db_session: AsyncSession) -> AsyncGenerator:
    # Override DB dependency to use the test session
    async def override_get_db():
        yield db_session

    # Override auth dependency to return test user directly
    async def override_get_current_user():
        return test_user

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    # Mock the graph so tests don't need a real LangGraph/OpenAI setup
    mock_graph = MagicMock()
    mock_graph.astream_events = AsyncMock(return_value=_mock_stream())
    app.state.graph = mock_graph

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client

    app.dependency_overrides.clear()


async def _mock_stream():
    """Yield a minimal valid stream of SSE-triggering events."""
    yield {
        "event": "on_chain_end",
        "name": "LangGraph",
        "data": {"output": {"is_clarifying": False, "clarification_q": None}},
    }
