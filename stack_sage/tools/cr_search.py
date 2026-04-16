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

    citations = [
        CRCitation(
            rule_number=row.rule_number,
            rule_text=row.rule_text,
            relevance_score=float(row.similarity),
        )
        for row in rows
    ]
    logger.debug("cr_search: retrieved passages", query=query[:80], count=len(citations))
    return citations
