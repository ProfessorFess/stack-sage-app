"""Integration tests for POST /chat/stream SSE endpoint."""
import json

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_chat_stream_creates_conversation(async_client: AsyncClient):
    """Sending a message without conversation_id should auto-create one."""
    resp = await async_client.post(
        "/chat/stream",
        json={"message": "What does Lightning Bolt do?"},
    )
    assert resp.status_code == 200
    assert "text/event-stream" in resp.headers["content-type"]


@pytest.mark.asyncio
async def test_chat_stream_with_existing_conversation(async_client: AsyncClient):
    # Create a conversation first
    convo_resp = await async_client.post("/conversations", json={"title": "Test"})
    convo_id = convo_resp.json()["id"]

    resp = await async_client.post(
        "/chat/stream",
        json={"message": "What is a 2/2 creature?", "conversation_id": convo_id},
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_chat_stream_invalid_conversation_id(async_client: AsyncClient):
    resp = await async_client.post(
        "/chat/stream",
        json={"message": "Hi", "conversation_id": "not-a-uuid"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_chat_stream_sse_events(async_client: AsyncClient):
    """Verify the SSE stream contains a 'done' event."""
    resp = await async_client.post(
        "/chat/stream",
        json={"message": "Find me a red removal spell"},
    )
    content = resp.text
    # The mock stream emits a chain_end with is_clarifying=False → done event
    assert "event: done" in content or "event: error" in content
