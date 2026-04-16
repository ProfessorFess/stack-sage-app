"""Integration tests for /decks CRUD and /decks/import."""
import uuid
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from stack_sage.graph.outputs import CardData

# A minimal CardData returned by mocked Scryfall lookups
_LIGHTNING_BOLT = CardData(
    scryfall_id="abc-bolt-123",
    name="Lightning Bolt",
    oracle_text="Lightning Bolt deals 3 damage to any target.",
    mana_cost="{R}",
    cmc=1.0,
    type_line="Instant",
    colors=["R"],
    legalities={"modern": "legal", "standard": "not_legal", "pioneer": "not_legal"},
    image_uri="https://example.com/bolt.jpg",
)

_COUNTERSPELL = CardData(
    scryfall_id="abc-counter-456",
    name="Counterspell",
    oracle_text="Counter target spell.",
    mana_cost="{U}{U}",
    cmc=2.0,
    type_line="Instant",
    colors=["U"],
    legalities={"modern": "not_legal", "legacy": "legal", "standard": "not_legal"},
    image_uri="https://example.com/counterspell.jpg",
)


# ── Helpers ───────────────────────────────────────────────────────────────────

async def _create_deck(
    client: AsyncClient,
    name: str = "Test Deck",
    format: str = "modern",
) -> dict:
    resp = await client.post(
        "/decks",
        json={"name": name, "format": format, "description": "A test deck"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# ── List ──────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_list_decks_empty(async_client: AsyncClient):
    resp = await async_client.get("/decks")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_list_decks_returns_created(async_client: AsyncClient):
    await _create_deck(async_client, name="Listed Deck")
    resp = await async_client.get("/decks")
    assert resp.status_code == 200
    names = [d["name"] for d in resp.json()]
    assert "Listed Deck" in names


# ── Create ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_create_deck_success(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks",
        json={"name": "My Modern Deck", "format": "modern", "description": "Testing"},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "My Modern Deck"
    assert data["format"] == "modern"
    assert data["description"] == "Testing"
    assert data["card_count"] == 0
    assert data["cards"] == []
    assert "id" in data


@pytest.mark.asyncio
async def test_create_deck_no_description(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks",
        json={"name": "Minimal Deck", "format": "legacy"},
    )
    assert resp.status_code == 201
    assert resp.json()["description"] is None


@pytest.mark.asyncio
async def test_create_deck_invalid_format(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks",
        json={"name": "Bad Format Deck", "format": "invalid_format"},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_deck_empty_name(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks",
        json={"name": "", "format": "modern"},
    )
    assert resp.status_code == 422


# ── Get ───────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_get_deck_success(async_client: AsyncClient):
    created = await _create_deck(async_client, name="Fetched Deck")
    resp = await async_client.get(f"/decks/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Fetched Deck"


@pytest.mark.asyncio
async def test_get_deck_not_found(async_client: AsyncClient):
    resp = await async_client.get(f"/decks/{uuid.uuid4()}")
    assert resp.status_code == 404


# ── Update ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_update_deck_name(async_client: AsyncClient):
    created = await _create_deck(async_client, name="Old Name")
    resp = await async_client.patch(
        f"/decks/{created['id']}",
        json={"name": "New Name"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "New Name"
    # Other fields unchanged
    assert resp.json()["format"] == created["format"]


@pytest.mark.asyncio
async def test_update_deck_format(async_client: AsyncClient):
    created = await _create_deck(async_client, format="modern")
    resp = await async_client.patch(
        f"/decks/{created['id']}",
        json={"format": "pioneer"},
    )
    assert resp.status_code == 200
    assert resp.json()["format"] == "pioneer"


@pytest.mark.asyncio
async def test_update_deck_not_found(async_client: AsyncClient):
    resp = await async_client.patch(
        f"/decks/{uuid.uuid4()}",
        json={"name": "Ghost"},
    )
    assert resp.status_code == 404


# ── Delete ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_delete_deck_success(async_client: AsyncClient):
    created = await _create_deck(async_client, name="To Delete")
    resp = await async_client.delete(f"/decks/{created['id']}")
    assert resp.status_code == 204

    # Confirm it's gone
    resp = await async_client.get(f"/decks/{created['id']}")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_deck_not_found(async_client: AsyncClient):
    resp = await async_client.delete(f"/decks/{uuid.uuid4()}")
    assert resp.status_code == 404


# ── Import ────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_import_deck_success(async_client: AsyncClient):
    decklist = "4 Lightning Bolt\n2 Counterspell"

    def _fake_get_card(name: str):
        return {"Lightning Bolt": _LIGHTNING_BOLT, "Counterspell": _COUNTERSPELL}[name]

    with patch(
        "stack_sage.services.deck_importer.get_card_by_name",
        side_effect=lambda name: _fake_get_card(name),
    ):
        resp = await async_client.post(
            "/decks/import",
            json={
                "name": "Imported Deck",
                "format": "modern",
                "decklist": decklist,
            },
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["deck"]["name"] == "Imported Deck"
    assert data["resolved"] == 2
    assert data["unresolved"] == []
    # Counterspell is not_legal in modern — should appear in warnings
    assert any("Counterspell" in w for w in data["warnings"])

    cards = data["deck"]["cards"]
    assert len(cards) == 2
    bolt = next(c for c in cards if c["card_name"] == "Lightning Bolt")
    assert bolt["quantity"] == 4
    assert bolt["board"] == "main"


@pytest.mark.asyncio
async def test_import_deck_with_sideboard(async_client: AsyncClient):
    decklist = "4 Lightning Bolt\n\n2 Counterspell"

    with patch(
        "stack_sage.services.deck_importer.get_card_by_name",
        side_effect=lambda name: {"Lightning Bolt": _LIGHTNING_BOLT, "Counterspell": _COUNTERSPELL}[name],
    ):
        resp = await async_client.post(
            "/decks/import",
            json={"name": "SB Deck", "format": "modern", "decklist": decklist},
        )

    assert resp.status_code == 201
    cards = resp.json()["deck"]["cards"]
    main = [c for c in cards if c["board"] == "main"]
    side = [c for c in cards if c["board"] == "sideboard"]
    assert len(main) == 1
    assert len(side) == 1
    assert main[0]["card_name"] == "Lightning Bolt"
    assert side[0]["card_name"] == "Counterspell"


@pytest.mark.asyncio
async def test_import_deck_unresolved_card(async_client: AsyncClient):
    from stack_sage.exceptions import CardNotFoundError

    decklist = "4 Lightning Bolt\n1 FakeCardThatDoesNotExist"

    with patch(
        "stack_sage.services.deck_importer.get_card_by_name",
        side_effect=lambda name: (
            _LIGHTNING_BOLT if name == "Lightning Bolt"
            else (_ for _ in ()).throw(CardNotFoundError(name))
        ),
    ):
        resp = await async_client.post(
            "/decks/import",
            json={"name": "Partial Deck", "format": "modern", "decklist": decklist},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["resolved"] == 1
    assert "FakeCardThatDoesNotExist" in data["unresolved"]


@pytest.mark.asyncio
async def test_import_deck_empty_decklist(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks/import",
        json={"name": "Empty", "format": "modern", "decklist": "   \n  "},
    )
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_import_deck_invalid_format(async_client: AsyncClient):
    resp = await async_client.post(
        "/decks/import",
        json={"name": "Bad", "format": "cube", "decklist": "4 Lightning Bolt"},
    )
    assert resp.status_code == 422
