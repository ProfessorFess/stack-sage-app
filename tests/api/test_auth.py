"""Integration tests for /users/register and /auth/token."""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_success(async_client: AsyncClient):
    resp = await async_client.post(
        "/users/register",
        json={"email": "new@example.com", "password": "securepassword"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "new@example.com"
    assert data["skill_level"] == "new"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(async_client: AsyncClient):
    payload = {"email": "dup@example.com", "password": "pass"}
    await async_client.post("/users/register", json=payload)
    resp = await async_client.post("/users/register", json=payload)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_get_me(async_client: AsyncClient):
    resp = await async_client.get("/users/me")
    assert resp.status_code == 200
    data = resp.json()
    assert "email" in data
    assert "skill_level" in data


@pytest.mark.asyncio
async def test_health(async_client: AsyncClient):
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
