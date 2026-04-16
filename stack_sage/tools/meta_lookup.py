"""
Meta search via Tavily — replaces the old cache/scrape approach.

Every meta question is answered with a fresh Tavily search against
authoritative MTG sources (MTGGoldfish, MTGTop8, ChannelFireball, etc.),
so the agent handles arbitrary questions: tier lists, colour analyses,
archetype breakdowns, card recommendations, and more.
"""
from tavily import AsyncTavilyClient

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger

logger = get_logger(__name__)

# Domains Tavily should prioritise for MTG meta content
_MTG_DOMAINS = [
    "mtggoldfish.com",
    "mtgtop8.com",
    "channelfireball.com",
    "tcgplayer.com",
    "moxfield.com",
    "mtgazone.com",
    "hareruyamtg.com",
    "reddit.com/r/magicTCG",
    "reddit.com/r/spikes",
]


async def tavily_meta_search(question: str, format: str) -> list[dict]:
    """
    Search for MTG meta information relevant to *question* and *format*.

    Returns a list of Tavily result dicts, each with:
      - title  (str)
      - url    (str)
      - content (str) — excerpt already extracted by Tavily
      - score  (float)

    On failure returns a single-item list with an error message so the
    calling agent can still produce a graceful response.
    """
    settings = get_settings()

    if not settings.TAVILY_API_KEY:
        logger.error("tavily_meta_search: TAVILY_API_KEY not set")
        return [{"title": "Configuration error", "url": "", "content": "TAVILY_API_KEY is not configured.", "score": 0.0}]

    # Build a natural-language query that combines format context with the
    # user's actual question so Tavily can surface the right pages.
    query = f"Magic: The Gathering {format} format — {question}"

    client = AsyncTavilyClient(api_key=settings.TAVILY_API_KEY)
    try:
        response = await client.search(
            query=query,
            search_depth="advanced",
            max_results=6,
            include_domains=_MTG_DOMAINS,
        )
        results = response.get("results", [])
        logger.info(
            "tavily_meta_search: results retrieved",
            format=format,
            query=query,
            count=len(results),
        )
        return results or [{"title": "No results", "url": "", "content": "No relevant meta data found.", "score": 0.0}]
    except Exception as exc:
        logger.warning("tavily_meta_search: search failed", error=str(exc), format=format)
        return [{"title": "Search error", "url": "", "content": f"Tavily search failed: {exc}", "score": 0.0}]
