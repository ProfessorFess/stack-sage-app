"""
Scryfall bulk data seed script.

Downloads the oracle-cards bulk data JSON from Scryfall and upserts all
cards into the local cards table. Safe to re-run (upserts on scryfall_id).

Usage:
    python -m stack_sage.services.scryfall_seed
    make seed-cards
"""
import asyncio
import gzip
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.config import get_settings
from stack_sage.core.logging import configure_logging, get_logger
from stack_sage.db.models import Card
from stack_sage.db.session import get_session_factory

logger = get_logger(__name__)

BATCH_SIZE = 500

# Scryfall rejects API requests without a descriptive User-Agent and an Accept header
# (it answers with a small error object instead of the bulk-data index).
SCRYFALL_HEADERS = {"User-Agent": "StackSage/0.2 (MTG rules judge; class project)", "Accept": "application/json"}


def _parse_card(data: dict) -> dict:
    image_uri = None
    if "image_uris" in data:
        image_uri = data["image_uris"].get("normal") or data["image_uris"].get("small")
    elif "card_faces" in data and data["card_faces"]:
        face = data["card_faces"][0]
        if "image_uris" in face:
            image_uri = face["image_uris"].get("normal")

    prices = data.get("prices") or {}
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
        "prices_usd": prices.get("usd"),
        "prices_usd_foil": prices.get("usd_foil"),
        "cached_at": datetime.now(timezone.utc),
    }


def _parse_bulk(body: bytes, url: str) -> list[dict]:
    """Bulk files are a JSON array (.json) or JSON Lines (.jsonl), optionally gzipped."""
    if body[:2] == b"\x1f\x8b":  # gzip magic number
        body = gzip.decompress(body)
    text = body.decode("utf-8")
    if url.split("?")[0].endswith((".jsonl", ".jsonl.gz")) or not text.lstrip().startswith("["):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return json.loads(text)


async def seed() -> None:
    configure_logging()
    settings = get_settings()
    factory = get_session_factory()

    logger.info("seed: fetching bulk data index from Scryfall")
    async with httpx.AsyncClient(timeout=30, headers=SCRYFALL_HEADERS, follow_redirects=True) as client:
        index_resp = await client.get(settings.SCRYFALL_BULK_DATA_URL)
        index_resp.raise_for_status()
        index = index_resp.json()
        # Scryfall replaced the JSON-array `download_uri` with a gzipped JSON Lines
        # `jsonl_download_uri` (seen Oct 2026). Accept either.
        download_url = index.get("download_uri") or index.get("jsonl_download_uri")
        if not download_url:
            raise RuntimeError(f"Scryfall didn't return a bulk-data download link: {index}")

        logger.info("seed: downloading bulk data", url=download_url)
        bulk_resp = await client.get(download_url, timeout=300)
        bulk_resp.raise_for_status()
        cards_raw = _parse_bulk(bulk_resp.content, download_url)

    total = len(cards_raw)
    logger.info("seed: downloaded cards", total=total)

    batch: list[dict] = []
    inserted = 0

    async with factory() as session:
        for i, raw in enumerate(cards_raw):
            try:
                batch.append(_parse_card(raw))
            except Exception as exc:
                logger.warning("seed: skipping card", card_id=raw.get("id"), error=str(exc))
                continue

            if len(batch) >= BATCH_SIZE:
                stmt = (
                    pg_insert(Card)
                    .values(batch)
                    .on_conflict_do_update(
                        index_elements=["scryfall_id"],
                        set_={
                        "cached_at": datetime.now(timezone.utc),
                        "legalities": pg_insert(Card).excluded.legalities,
                        "prices_usd": pg_insert(Card).excluded.prices_usd,
                        "prices_usd_foil": pg_insert(Card).excluded.prices_usd_foil,
                    },
                    )
                )
                await session.execute(stmt)
                await session.commit()
                inserted += len(batch)
                logger.info("seed: progress", inserted=inserted, total=total)
                batch = []

        if batch:
            stmt = (
                pg_insert(Card)
                .values(batch)
                .on_conflict_do_update(
                    index_elements=["scryfall_id"],
                    set_={
                        "cached_at": datetime.now(timezone.utc),
                        "legalities": pg_insert(Card).excluded.legalities,
                        "prices_usd": pg_insert(Card).excluded.prices_usd,
                        "prices_usd_foil": pg_insert(Card).excluded.prices_usd_foil,
                    },
                )
            )
            await session.execute(stmt)
            await session.commit()
            inserted += len(batch)

    logger.info("seed: complete", total_inserted=inserted)


if __name__ == "__main__":
    asyncio.run(seed())
