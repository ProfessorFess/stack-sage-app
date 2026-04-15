"""Integration tests for /conversations CRUD."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_conversations_empty(async_client: AsyncClient):
    resp = await async_client.get("/conversations")
    assert resp.status_code == 200
    assert resp.json() == []


@pytest.mark.asyncio
async def test_create_conversation(async_client: AsyncClient):
    resp = await async_client.post("/conversations", json={"title": "My Pioneer Deck Chat"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "My Pioneer Deck Chat"
    assert "thread_id" in data
    assert "id" in data


@pytest.mark.asyncio
async def test_delete_conversation(async_client: AsyncClient):
    # Create first
    create_resp = await async_client.post("/conversations", json={"title": "Temp"})
    convo_id = create_resp.json()["id"]

    # Delete
    del_resp = await async_client.delete(f"/conversations/{convo_id}")
    assert del_resp.status_code == 204

    # Confirm gone
    list_resp = await async_client.get("/conversations")
    ids = [c["id"] for c in list_resp.json()]
    assert convo_id not in ids


@pytest.mark.asyncio
async def test_delete_nonexistent_conversation(async_client: AsyncClient):
    import uuid
    resp = await async_client.delete(f"/conversations/{uuid.uuid4()}")
    assert resp.status_code == 404
