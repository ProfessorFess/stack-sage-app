"""
Synergy scorer — finds cards that embed near the seed cards' centroid.

Strategy:
1. Fetch embeddings for seed cards from card_embeddings.
2. Compute centroid (mean embedding).
3. Run pgvector nearest-neighbor search to find similar cards.
4. Filter by format legality.
5. Exclude cards already in the deck.

Graceful degradation: if seed cards are absent from card_embeddings (e.g. a
newly released set that hasn't been re-seeded yet), or any DB/vector error
occurs, returns SYNERGY_UNAVAILABLE_SENTINEL instead of raising.
"""
from sqlalchemy import text

from stack_sage.core.logging import get_logger
from stack_sage.db.session import get_session_factory
from stack_sage.graph.outputs import CardSuggestion

logger = get_logger(__name__)

SYNERGY_UNAVAILABLE_SENTINEL = (
    "[SYNERGY UNAVAILABLE: Card not in embedding database. "
    "Use heuristic evaluation based on mana cost and oracle text.]"
)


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
) -> list[CardSuggestion] | str:
    """
    Returns up to k card suggestions based on embedding similarity to seed cards.

    Returns SYNERGY_UNAVAILABLE_SENTINEL (a str) instead of raising when:
    - None of the seed cards exist in card_embeddings (un-seeded new set).
    - Any DB or pgvector error occurs during centroid calculation or ANN search.
    """
    try:
        embeddings = await _get_card_embeddings(seed_card_ids)
    except Exception as exc:
        logger.warning(
            "synergy_scorer: failed to fetch card embeddings",
            seed_count=len(seed_card_ids),
            error=str(exc),
        )
        return SYNERGY_UNAVAILABLE_SENTINEL

    if not embeddings:
        if seed_card_ids:
            # Seed cards exist in the deck but are absent from card_embeddings —
            # most likely a newly released set that hasn't been re-seeded yet.
            logger.warning(
                "synergy_scorer: no embeddings found for seed cards",
                seed_count=len(seed_card_ids),
            )
            return SYNERGY_UNAVAILABLE_SENTINEL
        return []

    try:
        centroid = _centroid(embeddings)
        centroid_str = f"[{','.join(str(v) for v in centroid)}]"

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
    except Exception as exc:
        logger.warning(
            "synergy_scorer: centroid/ANN query failed",
            error=str(exc),
        )
        return SYNERGY_UNAVAILABLE_SENTINEL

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
