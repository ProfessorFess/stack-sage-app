"""
Meta data lookup — cache-first, live search fallback.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.models import MetaSnapshot
from stack_sage.db.session import get_session_factory

logger = get_logger(__name__)


async def get_cached_meta(format: str) -> MetaSnapshot | None:
    """Return the most recent meta snapshot within TTL, or None."""
    settings = get_settings()
    ttl = timedelta(hours=settings.META_CACHE_TTL_HOURS)
    cutoff = datetime.now(timezone.utc) - ttl

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(MetaSnapshot)
            .where(MetaSnapshot.format == format.lower())
            .where(MetaSnapshot.fetched_at >= cutoff)
            .order_by(MetaSnapshot.fetched_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()


async def get_meta_age_hours(snapshot: MetaSnapshot) -> float:
    now = datetime.now(timezone.utc)
    fetched = snapshot.fetched_at
    if fetched.tzinfo is None:
        fetched = fetched.replace(tzinfo=timezone.utc)
    return (now - fetched).total_seconds() / 3600


async def live_meta_search(format: str) -> str:
    """
    Fallback: perform a web search for current meta data.
    Uses httpx to query a structured meta source (MTGGoldfish).
    Returns raw text for the LLM to parse.
    """
    import httpx

    urls = {
        "standard": "https://www.mtggoldfish.com/metagame/standard/full",
        "pioneer": "https://www.mtggoldfish.com/metagame/pioneer/full",
        "modern": "https://www.mtggoldfish.com/metagame/modern/full",
        "legacy": "https://www.mtggoldfish.com/metagame/legacy/full",
        "commander": "https://www.mtggoldfish.com/metagame/commander/full",
    }
    url = urls.get(format.lower())
    if not url:
        return f"No live meta source configured for format: {format}"

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                url,
                headers={"User-Agent": "StackSage/0.1 (MTG AI Companion)"},
            )
            resp.raise_for_status()
            # Return first 3000 chars — enough for tier list parsing
            return resp.text[:3000]
    except Exception as exc:
        logger.warning("live_meta_search: request failed", format=format, error=str(exc))
        return f"Live meta data unavailable for {format}: {exc}"
