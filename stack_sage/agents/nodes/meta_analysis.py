"""
meta_analysis_agent node — cache-first, live search fallback.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.outputs import MetaAnalysisResult, TierEntry
from stack_sage.graph.state import StackSageState
from stack_sage.tools.meta_lookup import get_cached_meta, get_meta_age_hours, live_meta_search

logger = get_logger(__name__)

_META_SYSTEM = """\
You are a Magic: The Gathering meta analyst. You have been provided meta data for a format.
Extract and summarize:
1. Top 5 tier 1 decks with brief descriptions
2. Any notable matchup dynamics
3. Whether the meta is currently stable or in flux

Be concise and format-specific. Mention the data source age.
"""


async def meta_analysis_agent(state: StackSageState) -> dict:
    settings = get_settings()
    format = state.get("active_format") or "modern"

    # Check cache
    snapshot = await get_cached_meta(format)
    is_live = False
    age_hours: float | None = None
    source = "cache"

    if snapshot:
        age_hours = await get_meta_age_hours(snapshot)
        meta_text = str(snapshot.data)
        source = snapshot.source
    else:
        # Cache miss — fetch live
        logger.info("meta_analysis: cache miss, fetching live", format=format)
        meta_text = await live_meta_search(format)
        is_live = True
        source = "live_mtggoldfish"

    # Build tier list from cached data if available
    tier_list: list[TierEntry] = []
    if snapshot and "tiers" in snapshot.data:
        for entry in snapshot.data["tiers"][:10]:
            tier_list.append(
                TierEntry(
                    deck_name=entry.get("deck_name", "Unknown"),
                    tier=entry.get("tier", "?"),
                    win_rate=None,
                    play_rate=entry.get("play_rate"),
                )
            )

    # LLM synthesis for matchup notes and summary
    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0.2,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=_META_SYSTEM),
            HumanMessage(
                content=(
                    f"Format: {format}\n"
                    f"User question: {last_human}\n\n"
                    f"Meta data:\n{meta_text[:2000]}"
                )
            ),
        ]
    )

    matchup_notes = response.content

    logger.info(
        "meta_analysis: complete",
        format=format,
        is_live=is_live,
        tier_count=len(tier_list),
    )

    result = MetaAnalysisResult(
        format=format,
        tier_list=tier_list,
        matchup_notes=matchup_notes,
        source=source,
        data_age_hours=age_hours,
        is_live_data=is_live,
    )
    return {"agent_outputs": state.get("agent_outputs", []) + [result]}
