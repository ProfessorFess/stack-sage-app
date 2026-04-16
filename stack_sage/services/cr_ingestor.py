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

# Matches rule number headers at the start of a line. Two formats exist in the
# official CR text file:
#   "613.1. The values..."   — top-level rules have a trailing period
#   "613.1a Layer 1: ..."    — letter-suffixed subrules have NO trailing period
# The trailing period is made optional (\.?) so both formats are captured.
RULE_HEADER = re.compile(r"^(\d{3}\.\w+\.?)\s+", re.MULTILINE)

BATCH_SIZE = 100
EMBED_MODEL = "text-embedding-3-small"

# text-embedding-3-small has an 8192-token hard limit. CR rule bodies are ASCII
# prose, so ~1 char ≈ 1 token. 6000 chars gives comfortable headroom and still
# captures the full meaningful content of every rule (the longest legitimate rule
# bodies are ~1500 chars; anything beyond that is boilerplate/copyright appended
# to the final rule by the slice-to-EOF strategy).
MAX_RULE_CHARS = 6000


def _parse_cr_file(path: Path) -> list[tuple[str, str]]:
    """
    Returns list of (rule_number, rule_text) tuples.

    Parsing strategy: find every rule header position, then slice the raw text
    between consecutive headers to capture the full rule body (including
    multi-line text, examples, and parenthetical reminder text).

    Internal newlines are normalised to a single space. Bodies are capped at
    MAX_RULE_CHARS to stay within the OpenAI embedding token limit — the last
    rule in the file would otherwise swallow the entire copyright/credits block.
    """
    text = path.read_text(encoding="utf-8")
    chunks: list[tuple[str, str]] = []

    matches = list(RULE_HEADER.finditer(text))
    for i, match in enumerate(matches):
        rule_number = match.group(1).rstrip(".")
        body_start = match.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        raw_body = text[body_start:body_end]

        rule_text = " ".join(raw_body.split())[:MAX_RULE_CHARS]

        if len(rule_text) >= 10:
            chunks.append((rule_number, rule_text))

    logger.info("cr_ingestor: parsed rules", count=len(chunks))
    return chunks


async def _embed_single(client: AsyncOpenAI, text: str) -> list[float] | None:
    """Embed one rule text, returning None on failure so the caller can skip it."""
    try:
        response = await client.embeddings.create(model=EMBED_MODEL, input=text)
        return response.data[0].embedding
    except Exception as exc:
        logger.warning("cr_ingestor: single embedding failed", error=str(exc), text_preview=text[:80])
        return None


async def _embed_batch(client: AsyncOpenAI, texts: list[str]) -> list[list[float] | None]:
    """
    Embed a batch of texts. On any batch-level error (e.g. one item still too
    long after truncation, transient API failure), falls back to one-by-one so a
    single bad rule can't abort the entire ingest.
    """
    try:
        response = await client.embeddings.create(model=EMBED_MODEL, input=texts)
        return [item.embedding for item in response.data]
    except Exception as exc:
        logger.warning(
            "cr_ingestor: batch embedding failed — retrying one-by-one",
            batch_size=len(texts),
            error=str(exc),
        )
        return [await _embed_single(client, t) for t in texts]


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
    skipped = 0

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
            if embeddings[j] is not None
        ]

        skipped += len(batch) - len(rows)

        if rows:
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

        processed += len(rows)
        logger.info("cr_ingestor: progress", processed=processed, skipped=skipped, total=total)

    logger.info("cr_ingestor: complete", total=processed, skipped=skipped)


if __name__ == "__main__":
    asyncio.run(ingest())
