"""
LangChain tools for CR rules access.

Two tools expose the CR database to the single tool-calling agent:
- lookup_rules: exact DB lookup by rule number (reason-then-verify pattern)
- search_rules: semantic similarity search for when rule numbers are unknown
"""
from langchain_core.tools import tool
from sqlalchemy import select

from stack_sage.core.logging import get_logger
from stack_sage.db.models import CRPassage
from stack_sage.db.session import get_session_factory

logger = get_logger(__name__)


@tool
async def lookup_rules(rule_numbers: list[str]) -> str:
    """
    Look up specific CR rules by their exact rule number (e.g. "613.7", "702.15b").

    Use this after reasoning about which rules apply to the question — identify
    the rule numbers from your knowledge of the Comprehensive Rules, then call
    this to retrieve the current verified rule text from the database.

    Returns the rule text for each found number. Rules not found in the database
    are flagged so you know to treat them as unverified.
    """
    if not rule_numbers:
        return "No rule numbers provided."

    factory = get_session_factory()
    async with factory() as session:
        result = await session.execute(
            select(CRPassage).where(CRPassage.rule_number.in_(rule_numbers))
        )
        rows = {r.rule_number: r.rule_text for r in result.scalars()}

    lines = []
    for num in rule_numbers:
        if num in rows:
            lines.append(f"CR {num}: {rows[num]}")
        else:
            lines.append(f"CR {num}: [NOT FOUND IN DATABASE — cite as unverified]")

    logger.info("lookup_rules: retrieved", requested=len(rule_numbers), found=len(rows))
    return "\n\n".join(lines)


@tool
async def search_rules(query: str) -> str:
    """
    Semantic search of the CR database using natural language.

    Use this when you don't know the specific rule number — describe what rule
    you're looking for and retrieve the most relevant passages. Falls back
    gracefully if no relevant passages are found.
    """
    from stack_sage.tools.cr_search import search_rules as _search

    citations = await _search(query, k=6)
    if not citations:
        return "No relevant CR passages found for this query."

    logger.info("search_rules: retrieved", query=query[:80], count=len(citations))
    return "\n\n".join(
        f"CR {c.rule_number} (relevance {c.relevance_score:.2f}):\n{c.rule_text}"
        for c in citations
    )
