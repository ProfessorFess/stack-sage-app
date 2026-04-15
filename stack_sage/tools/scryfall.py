"""
Scryfall API wrapper with Postgres cache.

All public functions check the cards table first (24hr TTL).
On cache miss: fetch from Scryfall, write to cache, return.

Rate limiting: Scryfall allows 10 req/s. A module-level asyncio semaphore caps
concurrent live requests to 10 and a per-second token bucket ensures we don't
burst above that limit even across concurrent coroutines.
"""
import asyncio
import re
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.models import Card
from stack_sage.db.session import get_session_factory
from stack_sage.exceptions import CardNotFoundError, ScryfallError
from stack_sage.graph.outputs import CardData

logger = get_logger(__name__)

SCRYFALL_BASE = "https://api.scryfall.com"

# ── Rate limiter ──────────────────────────────────────────────────────────────
# Scryfall's public policy: max 10 requests/second, ~50-100ms between requests.
# We use a semaphore to cap concurrency and a token-bucket to enforce the rate.
_SCRYFALL_SEMAPHORE = asyncio.Semaphore(10)
_RATE_LOCK = asyncio.Lock()
_REQUEST_TIMES: list[float] = []  # sliding window of recent request timestamps


async def _scryfall_rate_limit() -> None:
    """Acquire the rate limiter slot. Blocks if we've hit 10 req/s."""
    async with _RATE_LOCK:
        now = time.monotonic()
        # Discard timestamps older than 1 second
        cutoff = now - 1.0
        while _REQUEST_TIMES and _REQUEST_TIMES[0] < cutoff:
            _REQUEST_TIMES.pop(0)

        if len(_REQUEST_TIMES) >= 10:
            # Sleep until the oldest request ages out of the window
            sleep_for = 1.0 - (now - _REQUEST_TIMES[0]) + 0.005  # 5ms buffer
            if sleep_for > 0:
                await asyncio.sleep(sleep_for)
            # Re-prune after sleeping
            now = time.monotonic()
            cutoff = now - 1.0
            while _REQUEST_TIMES and _REQUEST_TIMES[0] < cutoff:
                _REQUEST_TIMES.pop(0)

        _REQUEST_TIMES.append(time.monotonic())


def _is_stale(cached_at: datetime) -> bool:
    settings = get_settings()
    ttl = timedelta(hours=settings.SCRYFALL_CACHE_TTL_HOURS)
    return datetime.now(timezone.utc) - cached_at.replace(tzinfo=timezone.utc) > ttl


def _row_to_card_data(row: Card) -> CardData:
    return CardData(
        scryfall_id=row.scryfall_id,
        name=row.name,
        oracle_text=row.oracle_text,
        mana_cost=row.mana_cost,
        cmc=row.cmc,
        type_line=row.type_line,
        colors=row.colors,
        legalities=row.legalities,
        image_uri=row.image_uri,
    )


def _api_json_to_card(data: dict) -> dict:
    """Normalize a Scryfall card JSON object to our DB schema."""
    image_uri = None
    if "image_uris" in data:
        image_uri = data["image_uris"].get("normal") or data["image_uris"].get("small")
    elif "card_faces" in data and data["card_faces"]:
        face = data["card_faces"][0]
        if "image_uris" in face:
            image_uri = face["image_uris"].get("normal")

    return {
        "scryfall_id": data["id"],
        "name": data["name"],
        "oracle_text": data.get("oracle_text") or (
            " // ".join(f.get("oracle_text", "") for f in data.get("card_faces", []))
        ),
        "mana_cost": data.get("mana_cost"),
        "cmc": data.get("cmc"),
        "type_line": data.get("type_line"),
        "power": data.get("power"),
        "toughness": data.get("toughness"),
        "colors": data.get("colors", []),
        "color_identity": data.get("color_identity", []),
        "legalities": data.get("legalities", {}),
        "keywords": data.get("keywords", []),
        "image_uri": image_uri,
        "cached_at": datetime.now(timezone.utc),
    }


async def _upsert_card(card_data: dict) -> None:
    factory = get_session_factory()
    async with factory() as session:
        stmt = (
            pg_insert(Card)
            .values(**card_data)
            .on_conflict_do_update(
                index_elements=["scryfall_id"],
                set_={k: v for k, v in card_data.items() if k != "scryfall_id"},
            )
        )
        await session.execute(stmt)
        await session.commit()


async def get_card_by_name(name: str) -> CardData:
    """Exact then fuzzy name match. Checks cache first."""
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(select(Card).where(Card.name == name))
        row = result.scalar_one_or_none()

    if row and not _is_stale(row.cached_at):
        return _row_to_card_data(row)

    # Cache miss or stale — fetch from Scryfall
    async with _SCRYFALL_SEMAPHORE:
        await _scryfall_rate_limit()
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(
                    f"{SCRYFALL_BASE}/cards/named",
                    params={"exact": name},
                )
                if resp.status_code == 404:
                    # Try fuzzy — counts as a second request
                    await _scryfall_rate_limit()
                    resp = await client.get(
                        f"{SCRYFALL_BASE}/cards/named",
                        params={"fuzzy": name},
                    )
                resp.raise_for_status()
                data = resp.json()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    raise CardNotFoundError(name)
                raise ScryfallError(str(exc))
            except httpx.RequestError as exc:
                raise ScryfallError(str(exc))

    card_dict = _api_json_to_card(data)
    await _upsert_card(card_dict)
    return CardData(
        scryfall_id=card_dict["scryfall_id"],
        name=card_dict["name"],
        oracle_text=card_dict["oracle_text"],
        mana_cost=card_dict["mana_cost"],
        cmc=card_dict["cmc"],
        type_line=card_dict["type_line"],
        colors=card_dict["colors"],
        legalities=card_dict["legalities"],
        image_uri=card_dict["image_uri"],
    )


async def search_cards(query: str, format_filter: str | None = None) -> list[CardData]:
    """
    Full Scryfall search query syntax. Results are cached individually.
    Returns up to 20 cards (one page).
    """
    params: dict = {"q": query, "order": "edhrec", "unique": "cards"}
    if format_filter:
        params["q"] += f" f:{format_filter}"

    async with _SCRYFALL_SEMAPHORE:
        await _scryfall_rate_limit()
        async with httpx.AsyncClient(timeout=10) as client:
            try:
                resp = await client.get(f"{SCRYFALL_BASE}/cards/search", params=params)
                if resp.status_code == 404:
                    return []
                resp.raise_for_status()
                data = resp.json()
            except httpx.HTTPStatusError as exc:
                raise ScryfallError(str(exc))
            except httpx.RequestError as exc:
                raise ScryfallError(str(exc))

    cards: list[CardData] = []
    for card_json in data.get("data", [])[:20]:
        card_dict = _api_json_to_card(card_json)
        await _upsert_card(card_dict)
        cards.append(
            CardData(
                scryfall_id=card_dict["scryfall_id"],
                name=card_dict["name"],
                oracle_text=card_dict["oracle_text"],
                mana_cost=card_dict["mana_cost"],
                cmc=card_dict["cmc"],
                type_line=card_dict["type_line"],
                colors=card_dict["colors"],
                legalities=card_dict["legalities"],
                image_uri=card_dict["image_uri"],
            )
        )
    return cards


async def check_legality(card_name: str, format: str) -> bool:
    """Returns True if the card is legal in the given format."""
    try:
        card = await get_card_by_name(card_name)
        status = card.legalities.get(format.lower(), "not_legal")
        return status == "legal"
    except CardNotFoundError:
        return False
