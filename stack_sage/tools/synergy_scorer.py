"""
Synergy scorer — finds cards that embed near the seed cards' centroid.

Strategy:
1. Fetch embeddings for seed cards from card_embeddings.
2. Compute centroid (mean embedding).
3. Run pgvector nearest-neighbor search to find similar cards.
4. Filter by format legality.
5. Exclude cards already in the deck.
"""
from openai import AsyncOpenAI
from sqlalchemy import text

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.session import get_session_factory
from stack_sage.graph.outputs import CardSuggestion

logger = get_logger(__name__)


async def _get_card_embeddings(scryfall_ids: list[str]) -> list[list[float]]:
    """Fetch embeddings for given card IDs from the DB."""
    if not scryfall_ids:
        return []
    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            text(
                "SELECT embedding FROM card_embeddings WHERE scryfall_id = ANY(:ids)"
            ),
            {"ids": scryfall_ids},
        )
        rows = result.fetchall()
    return [list(row.embedding) for row in rows]


def _centroid(embeddings: list[list[float]]) -> list[float]:
    if not embeddings:
        return []
    dims = len(embeddings[0])
    total = [0.0] * dims
    for emb in embeddings:
        for i, v in enumerate(emb):
            total[i] += v
    n = len(embeddings)
    return [v / n for v in total]


async def find_synergies(
    seed_card_ids: list[str],
    exclude_ids: set[str],
    format_filter: str | None = None,
    k: int = 20,
) -> list[CardSuggestion]:
    """
    Returns up to k card suggestions based on embedding similarity to seed cards.
    """
    embeddings = await _get_card_embeddings(seed_card_ids)
    if not embeddings:
        return []

    centroid = _centroid(embeddings)
    centroid_str = f"[{','.join(str(v) for v in centroid)}]"

    # Build exclusion and legality filters
    exclude_clause = ""
    params: dict = {"centroid": centroid_str, "k": k + len(exclude_ids)}

    format_clause = ""
    if format_filter:
        format_clause = f"AND c.legalities->>'{format_filter.lower()}' = 'legal'"

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            text(
                f"""
                SELECT c.scryfall_id, c.name, c.oracle_text,
                       1 - (ce.embedding <=> :centroid::vector) AS similarity
                FROM card_embeddings ce
                JOIN cards c ON c.scryfall_id = ce.scryfall_id
                WHERE c.oracle_text IS NOT NULL
                {format_clause}
                ORDER BY ce.embedding <=> :centroid::vector
                LIMIT :k
                """
            ),
            params,
        )
        rows = result.fetchall()

    suggestions: list[CardSuggestion] = []
    for row in rows:
        if row.scryfall_id in exclude_ids:
            continue
        suggestions.append(
            CardSuggestion(
                scryfall_id=row.scryfall_id,
                name=row.name,
                reason=f"High synergy with your deck theme (score: {row.similarity:.2f})",
                synergy_score=float(row.similarity),
            )
        )
        if len(suggestions) >= k:
            break

    return suggestions
