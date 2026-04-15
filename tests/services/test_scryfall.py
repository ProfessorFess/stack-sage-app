"""Unit tests for Scryfall cache and API wrapper."""
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from stack_sage.graph.outputs import CardData
from stack_sage.tools.scryfall import _is_stale


def test_is_stale_fresh():
    cached_at = datetime.now(timezone.utc)
    assert not _is_stale(cached_at)


def test_is_stale_old():
    cached_at = datetime.now(timezone.utc) - timedelta(hours=25)
    assert _is_stale(cached_at)


def test_is_stale_exactly_at_boundary():
    cached_at = datetime.now(timezone.utc) - timedelta(hours=24, seconds=1)
    assert _is_stale(cached_at)


@pytest.mark.asyncio
async def test_get_card_by_name_live_fetch():
    """Test that get_card_by_name calls Scryfall on cache miss."""
    from stack_sage.tools.scryfall import get_card_by_name

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "id": "abc-123",
        "name": "Lightning Bolt",
        "oracle_text": "Lightning Bolt deals 3 damage to any target.",
        "mana_cost": "{R}",
        "cmc": 1.0,
        "type_line": "Instant",
        "power": None,
        "toughness": None,
        "colors": ["R"],
        "color_identity": ["R"],
        "legalities": {"modern": "legal", "standard": "not_legal"},
        "keywords": [],
        "image_uris": {"normal": "https://example.com/bolt.jpg"},
    }
    mock_response.raise_for_status = MagicMock()

    with (
        patch("stack_sage.tools.scryfall.get_session_factory") as mock_factory,
        patch("stack_sage.tools.scryfall._upsert_card", new_callable=AsyncMock),
        patch("httpx.AsyncClient") as mock_client_cls,
    ):
        # Simulate cache miss
        mock_session = AsyncMock()
        mock_session.execute.return_value = MagicMock(scalar_one_or_none=MagicMock(return_value=None))
        mock_factory.return_value.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_factory.return_value.return_value.__aexit__ = AsyncMock(return_value=False)

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        mock_client_cls.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_cls.return_value.__aexit__ = AsyncMock(return_value=False)

        card = await get_card_by_name("Lightning Bolt")

    assert card.name == "Lightning Bolt"
    assert card.mana_cost == "{R}"
    assert card.legalities["modern"] == "legal"
