"""
Card embedder service.

Embeds oracle_text for all cards in the cards table and upserts into
card_embeddings. Run after seeding.

Usage:
    python -m stack_sage.services.card_embedder
"""
import asyncio

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.config import get_settings
from stack_sage.core.logging import configure_logging, get_logger
from stack_sage.db.models import Card, CardEmbedding
from stack_sage.db.session import get_session_factory

logger = get_logger(__name__)

BATCH_SIZE = 100


async def embed_cards() -> None:
    configure_logging()
    settings = get_settings()
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    factory = get_session_factory()

    # Find cards that don't have embeddings yet
    async with factory() as session:
        result = await session.execute(
            select(Card.scryfall_id, Card.oracle_text)
            .outerjoin(CardEmbedding, Card.scryfall_id == CardEmbedding.scryfall_id)
            .where(CardEmbedding.scryfall_id.is_(None))
            .where(Card.oracle_text.isnot(None))
        )
        cards_to_embed = result.fetchall()

    total = len(cards_to_embed)
    logger.info("card_embedder: cards to embed", total=total)

    processed = 0
    skipped = 0
    for i in range(0, total, BATCH_SIZE):
        batch = cards_to_embed[i : i + BATCH_SIZE]
        ids = [row.scryfall_id for row in batch]
        texts = [row.oracle_text for row in batch]

        try:
            response = await client.embeddings.create(
                model=settings.OPENAI_EMBEDDING_MODEL,
                input=texts,
            )
            embeddings = [item.embedding for item in response.data]
        except Exception as exc:
            # Batch-level failure (e.g. rate limit, transient API error).
            # Fall back to card-by-card so one bad oracle text can't block
            # the remaining cards in the batch.
            logger.warning(
                "card_embedder: batch embedding failed, retrying card-by-card",
                batch_start=i,
                batch_size=len(batch),
                error=str(exc),
            )
            embeddings = []
            for idx, (sid, oracle) in enumerate(zip(ids, texts)):
                try:
                    single = await client.embeddings.create(
                        model=settings.OPENAI_EMBEDDING_MODEL,
                        input=oracle,
                    )
                    embeddings.append(single.data[0].embedding)
                except Exception as card_exc:
                    logger.warning(
                        "card_embedder: skipping card — embedding failed",
                        scryfall_id=sid,
                        error=str(card_exc),
                    )
                    embeddings.append(None)
                    skipped += 1

        rows = [
            {"scryfall_id": ids[j], "embedding": embeddings[j]}
            for j in range(len(batch))
            if embeddings[j] is not None
        ]

        if rows:
            async with factory() as session:
                stmt = (
                    pg_insert(CardEmbedding)
                    .values(rows)
                    .on_conflict_do_update(
                        index_elements=["scryfall_id"],
                        set_={"embedding": pg_insert(CardEmbedding).excluded.embedding},
                    )
                )
                await session.execute(stmt)
                await session.commit()

        processed += len(rows)
        logger.info(
            "card_embedder: progress",
            processed=processed,
            skipped=skipped,
            total=total,
        )

    logger.info("card_embedder: complete", total=processed, skipped=skipped)


if __name__ == "__main__":
    asyncio.run(embed_cards())
