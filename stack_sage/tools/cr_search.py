"""
CR similarity search tool.

Embeds a query with text-embedding-3-small, runs pgvector cosine similarity
search against cr_embeddings, returns the top-k most relevant rule passages.
"""
from openai import AsyncOpenAI
from sqlalchemy import text

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.db.session import get_session_factory
from stack_sage.exceptions import EmbeddingError
from stack_sage.graph.outputs import CRCitation

logger = get_logger(__name__)

# Relative threshold strategy:
# - If the best available passage scores below _FLOOR, the corpus has nothing
#   relevant — treat as NO_CONTEXT regardless of how many rows were returned.
# - Otherwise, accept all passages within _BAND of the top score.
#   This handles composite-query embeddings that depress all scores uniformly
#   (e.g. a multi-domain question scoring 0.28 against a relevant rule still
#   wins if the next-best is 0.18).
_FLOOR = 0.20       # absolute minimum for the top result
_BAND = 0.15        # accept passages within this delta of the top score


async def _embed_query(query: str) -> list[float]:
    settings = get_settings()
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    try:
        response = await client.embeddings.create(
            model=settings.OPENAI_EMBEDDING_MODEL,
            input=query,
        )
        return response.data[0].embedding
    except Exception as exc:
        raise EmbeddingError(str(exc))


async def search_rules(query: str, k: int = 5) -> list[CRCitation]:
    """
    Returns top-k CR passages most similar to the query.
    Uses pgvector cosine distance (<=>).
    """
    embedding = await _embed_query(query)
    embedding_str = f"[{','.join(str(v) for v in embedding)}]"

    # asyncpg uses $N positional params; mixing :name with ::cast confuses the
    # parser.  Inline the validated embedding string (safe: it's only floats)
    # and pass k as the sole positional parameter.
    sql = text(
        f"""
        SELECT rule_number, rule_text,
               1 - (embedding <=> '{embedding_str}'::vector) AS similarity
        FROM cr_embeddings
        ORDER BY embedding <=> '{embedding_str}'::vector
        LIMIT :k
        """
    )

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(sql, {"k": k})
        rows = result.fetchall()

    if not rows:
        logger.warning("cr_search: NO_CONTEXT — query returned no rows", query=query[:80])
        return []

    top_score = max(float(row.similarity) for row in rows)

    if top_score < _FLOOR:
        logger.warning(
            "cr_search: NO_CONTEXT — top similarity below floor",
            query=query[:80],
            top_score=round(top_score, 4),
            floor=_FLOOR,
        )
        return []

    min_accepted = top_score - _BAND
    citations = [
        CRCitation(
            rule_number=row.rule_number,
            rule_text=row.rule_text,
            relevance_score=float(row.similarity),
        )
        for row in rows
        if float(row.similarity) >= min_accepted
    ]

    logger.debug(
        "cr_search: retrieved passages",
        query=query[:80],
        count=len(citations),
        top_score=round(top_score, 4),
        min_accepted=round(min_accepted, 4),
    )
    return citations
