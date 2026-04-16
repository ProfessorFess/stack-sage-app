"""
meta_analysis_agent node — Tavily-powered live meta search.

For every meta question the agent:
  1. Runs a Tavily search scoped to the active format and the user's exact
     question, targeting authoritative MTG sources.
  2. Feeds the raw search excerpts to a fast LLM that synthesises a
     structured answer (tier lists, card breakdowns, archetype shares, etc.)
     directly from the retrieved content.

This replaces the old cache/HTML-scrape pipeline and correctly handles
arbitrary questions such as:
  - "What is the best Standard deck?"
  - "What are the best blue cards in Pioneer?"
  - "How much of the Modern meta is aggro?"
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.outputs import MetaAnalysisResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.meta_lookup import tavily_meta_search

logger = get_logger(__name__)

_META_SYSTEM = """\
You are a Magic: The Gathering meta analyst with access to up-to-date search results.

Using ONLY the search results provided below, answer the user's question accurately and specifically.

Guidelines:
- Quote deck names, win-rates, and tier placements exactly as they appear in the sources.
- If the question asks about specific cards, colours, or archetypes, address those directly.
- If the question asks about archetype share (e.g. "how much of the meta is aggro"), estimate
  percentages from any play-rate data in the results.
- Cite the source site (e.g. MTGGoldfish, MTGTop8) when referencing specific data.
- If the search results do not contain enough information to fully answer the question,
  say so clearly rather than speculating.
- Do not use your training data — base your answer solely on the provided search results.
"""


def _format_search_results(results: list[dict]) -> str:
    """Convert Tavily result dicts into a plain-text block for the LLM prompt."""
    parts = []
    for r in results:
        title = r.get("title", "")
        url = r.get("url", "")
        content = r.get("content", "").strip()
        parts.append(f"### {title}\nSource: {url}\n{content}")
    return "\n\n".join(parts)


async def meta_analysis_agent(state: StackSageState) -> dict:
    settings = get_settings()
    format_ = state.get("active_format") or "modern"

    # Extract the user's question — prefer the focused meta sub-query from the
    # supervisor (strips out rules and deck-building context that would dilute
    # the Tavily search), falling back to last_human for simple queries.
    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    meta_query = (state.get("sub_queries") or {}).get("meta_analysis") or last_human

    # Search Tavily for relevant meta content
    search_results = await tavily_meta_search(meta_query, format_)
    results_text = _format_search_results(search_results)

    # Synthesise an answer with the fast LLM
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=_META_SYSTEM),
            HumanMessage(
                content=(
                    f"Format: {format_}\n"
                    f"User question: {meta_query}\n\n"
                    f"Search results:\n{results_text}"
                )
            ),
        ]
    )

    logger.info(
        "meta_analysis: complete",
        format=format_,
        sources=[r.get("url", "") for r in search_results],
    )

    result = MetaAnalysisResult(
        format=format_,
        tier_list=[],          # structured tier list not extracted here; LLM prose covers it
        matchup_notes=response.content,
        source="tavily",
        data_age_hours=0.0,    # always fresh
        is_live_data=True,
    )
    return {"agent_outputs": state.get("agent_outputs", []) + [result]}
