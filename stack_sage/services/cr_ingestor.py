"""
Comprehensive Rules ingestor.

Parses the official Wizards CR .txt file, splits into chunks by rule number
(###.X format), embeds with text-embedding-3-small, upserts into cr_embeddings.

Usage:
    python -m stack_sage.services.cr_ingestor
    make ingest-cr

Download the CR text from: https://magic.wizards.com/en/rules
Save as: data/comprehensive_rules.txt
"""
import asyncio
import re
from pathlib import Path

from openai import AsyncOpenAI
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.config import get_settings
from stack_sage.core.logging import configure_logging, get_logger
from stack_sage.db.models import CRPassage
from stack_sage.db.session import get_session_factory

logger = get_logger(__name__)

# Matches lines like "100.1." or "702.19a." — rule number headers
RULE_PATTERN = re.compile(r"^(\d{3}\.\w+\.)\s+(.+)", re.MULTILINE)

BATCH_SIZE = 100
EMBED_MODEL = "text-embedding-3-small"


def _parse_cr_file(path: Path) -> list[tuple[str, str]]:
    """
    Returns list of (rule_number, rule_text) tuples.
    Chunks on individual rule numbers (e.g. 100.1, 100.2a).
    """
    text = path.read_text(encoding="utf-8")
    chunks: list[tuple[str, str]] = []

    for match in RULE_PATTERN.finditer(text):
        rule_number = match.group(1).rstrip(".")
        rule_text = match.group(2).strip()
        if len(rule_text) >= 10:  # skip trivial headers
            chunks.append((rule_number, rule_text))

    logger.info("cr_ingestor: parsed rules", count=len(chunks))
    return chunks


async def _embed_batch(client: AsyncOpenAI, texts: list[str]) -> list[list[float]]:
    response = await client.embeddings.create(model=EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


async def ingest() -> None:
    configure_logging()
    settings = get_settings()
    cr_path = Path(settings.CR_TXT_PATH)

    if not cr_path.exists():
        logger.error(
            "cr_ingestor: CR file not found",
            path=str(cr_path),
            hint="Download from https://magic.wizards.com/en/rules",
        )
        return

    rules = _parse_cr_file(cr_path)
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    factory = get_session_factory()

    total = len(rules)
    processed = 0

    for i in range(0, total, BATCH_SIZE):
        batch = rules[i : i + BATCH_SIZE]
        rule_numbers = [r[0] for r in batch]
        rule_texts = [r[1] for r in batch]

        embeddings = await _embed_batch(client, rule_texts)

        rows = [
            {
                "rule_number": rule_numbers[j],
                "rule_text": rule_texts[j],
                "embedding": embeddings[j],
            }
            for j in range(len(batch))
        ]

        async with factory() as session:
            stmt = (
                pg_insert(CRPassage)
                .values(rows)
                .on_conflict_do_update(
                    constraint="uq_cr_rule_number",
                    set_={
                        "rule_text": pg_insert(CRPassage).excluded.rule_text,
                        "embedding": pg_insert(CRPassage).excluded.embedding,
                    },
                )
            )
            await session.execute(stmt)
            await session.commit()

        processed += len(batch)
        logger.info("cr_ingestor: progress", processed=processed, total=total)

    logger.info("cr_ingestor: complete", total=processed)


if __name__ == "__main__":
    asyncio.run(ingest())
