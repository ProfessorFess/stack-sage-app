"""
APScheduler meta sync job.

Fetches meta data from MTGGoldfish for each configured format and upserts
into meta_snapshots. Runs on startup and then on format-specific intervals.

The scheduler is started in the app lifespan if ENVIRONMENT != 'test'.
"""
import re
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.models import MetaSnapshot
from stack_sage.db.session import get_session_factory
from stack_sage.tools.meta_lookup import live_meta_search

logger = get_logger(__name__)

# Simple regex to extract deck names and percentages from MTGGoldfish HTML
_DECK_PATTERN = re.compile(
    r'class="deck-price-paper"[^>]*>.*?<span[^>]*>([^<]+)</span>.*?(\d+\.\d+)%',
    re.DOTALL,
)


def _parse_mtggoldfish_html(html: str, format: str) -> dict:
    """Extract rough tier list from MTGGoldfish HTML. Best-effort."""
    tiers: list[dict] = []
    for match in _DECK_PATTERN.finditer(html):
        deck_name = match.group(1).strip()
        share = float(match.group(2))
        # Assign tier based on play rate
        if share >= 10:
            tier = "1"
        elif share >= 5:
            tier = "2"
        elif share >= 2:
            tier = "3"
        else:
            tier = "4"
        tiers.append({"deck_name": deck_name, "tier": tier, "play_rate": share})

    return {
        "format": format,
        "source": "mtggoldfish",
        "tiers": tiers[:20],
        "raw_sample": html[:500],
    }


async def sync_format(format: str) -> None:
    logger.info("meta_sync: syncing", format=format)
    try:
        html = await live_meta_search(format)
        data = _parse_mtggoldfish_html(html, format)

        factory = get_session_factory()
        async with factory() as session:
            stmt = pg_insert(MetaSnapshot).values(
                format=format.lower(),
                source="mtggoldfish",
                data=data,
                fetched_at=datetime.now(timezone.utc),
            )
            await session.execute(stmt)
            await session.commit()

        logger.info("meta_sync: complete", format=format, decks=len(data.get("tiers", [])))
    except Exception as exc:
        logger.error("meta_sync: failed", format=format, error=str(exc))


def create_scheduler() -> AsyncIOScheduler:
    settings = get_settings()
    scheduler = AsyncIOScheduler()

    format_intervals = {
        "standard": settings.META_SYNC_STANDARD_INTERVAL_HOURS,
        "pioneer": settings.META_SYNC_PIONEER_INTERVAL_HOURS,
        "modern": settings.META_SYNC_MODERN_INTERVAL_HOURS,
        "legacy": settings.META_SYNC_LEGACY_INTERVAL_HOURS,
        "commander": settings.META_SYNC_COMMANDER_INTERVAL_HOURS,
    }

    for fmt, interval_hours in format_intervals.items():
        scheduler.add_job(
            sync_format,
            "interval",
            hours=interval_hours,
            args=[fmt],
            id=f"meta_sync_{fmt}",
            replace_existing=True,
        )

    return scheduler
