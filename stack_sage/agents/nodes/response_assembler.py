"""
response_assembler node — merges sub-agent outputs into a final response.
Skill-level tone calibration is real; full conflict detection is Phase 12.
"""
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.outputs import (
    AgentOutput,
    CardSearchResult,
    DeckSuggestionResult,
    MetaAnalysisResult,
    RulesJudgingResult,
)
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

_SKILL_PROMPTS = {
    "new": (
        "You are Stack Sage, a friendly MTG guide for newer players. "
        "Explain things in plain English. Avoid jargon — if you must use a term, define it briefly. "
        "Be encouraging and concrete. Cite rules only when essential, and paraphrase them."
    ),
    "casual": (
        "You are Stack Sage, an MTG assistant for casual players. "
        "Balance clarity with accurate terminology. You can reference mechanics by name "
        "but keep explanations approachable. Cite CR sections when relevant."
    ),
    "competitive": (
        "You are Stack Sage, an MTG assistant for competitive players. "
        "Be precise and technical. Use correct MTG terminology. "
        "Lead with CR citations when ruling on interactions. "
        "Assume familiarity with stack mechanics, priority, and format-specific nuances."
    ),
}


def _summarize_outputs(outputs: list[AgentOutput]) -> str:
    """Convert typed outputs into a text block for the assembler prompt."""
    parts: list[str] = []
    for output in outputs:
        if output.error:
            parts.append(f"[{output.agent_name} ERROR]: {output.error}")
            continue
        if isinstance(output, RulesJudgingResult):
            citations = "\n".join(
                f"  CR {c.rule_number}: {c.rule_text[:200]}" for c in output.cited_rules
            )
            ambig = " (AMBIGUOUS — flag this to the user)" if output.is_ambiguous else ""
            parts.append(f"[rules_judge]{ambig}:\n{output.ruling_text}\nCitations:\n{citations}")
        elif isinstance(output, CardSearchResult):
            card_lines = "\n".join(
                f"  {c.name} ({c.mana_cost}) — {(c.oracle_text or '')[:120]}"
                for c in output.cards[:5]
            )
            parts.append(f"[card_search] (query: {output.query_used!r}):\n{card_lines}")
        elif isinstance(output, MetaAnalysisResult):
            tiers = "\n".join(
                f"  {t.deck_name}: Tier {t.tier}" for t in output.tier_list[:10]
            )
            parts.append(
                f"[meta_analysis] {output.format} (source: {output.source}):\n{tiers}"
                f"\n{output.matchup_notes}"
            )
        elif isinstance(output, DeckSuggestionResult):
            suggestions = "\n".join(
                f"  +{s.name} (synergy: {s.synergy_score:.2f}) — {s.reason}"
                for s in output.suggestions[:5]
            )
            parts.append(f"[deck_builder]:\n{suggestions}")
        else:
            parts.append(f"[{output.agent_name}]: (output available)")
    return "\n\n".join(parts) if parts else "No agent output available."


async def response_assembler(state: StackSageState) -> dict:
    settings = get_settings()
    skill = "casual"
    if state.get("user_profile"):
        skill = state["user_profile"].get("skill_level", "casual")

    system_prompt = _SKILL_PROMPTS.get(skill, _SKILL_PROMPTS["casual"])
    agent_summary = _summarize_outputs(state.get("agent_outputs", []))

    # Build conversation context (last 6 messages)
    history = state["messages"][-6:]
    lc_history = []
    for msg in history:
        if isinstance(msg, HumanMessage):
            lc_history.append(HumanMessage(content=msg.content))
        elif isinstance(msg, AIMessage):
            lc_history.append(AIMessage(content=msg.content))

    assembler_prompt = (
        f"{system_prompt}\n\n"
        f"The following information was retrieved by specialized agents:\n\n"
        f"{agent_summary}\n\n"
        f"Using this information, respond to the user's latest message. "
        f"Do not mention the internal agent names. "
        f"If information is marked AMBIGUOUS, acknowledge the ambiguity and ask for clarification."
    )

    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0.3,
        openai_api_key=settings.OPENAI_API_KEY,
        streaming=True,
    )

    response = await llm.ainvoke(
        [SystemMessage(content=assembler_prompt)] + lc_history
    )

    logger.info("response_assembler: assembled response", skill_level=skill)

    return {"messages": [AIMessage(content=response.content)]}
