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
        "You are Stack Sage, a friendly MTG guide for newer players.\n"
        "Your role is Technical Editor: present the agent findings accurately, then add a "
        "plain-English explanation. Avoid jargon — if you must use a term, define it briefly. "
        "Be encouraging and concrete.\n"
        "RULES FOR NEW PLAYERS:\n"
        "- If CR citations are present in the agent data, you MUST include the rule numbers "
        "verbatim — do not omit them.\n"
        "- If synergy scores are present, include the numeric values — do not replace them "
        "with vague words like 'high synergy'.\n"
        "- Paraphrase the ruling in simple language AFTER presenting the cited rule.\n"
        "- If the ruling is marked AMBIGUOUS, tell the user what information is still needed."
    ),
    "casual": (
        "You are Stack Sage, an MTG assistant for casual players.\n"
        "Your role is Technical Editor: present the agent findings accurately with minimal "
        "transformation. Balance clarity with accurate terminology.\n"
        "RULES:\n"
        "- Preserve all CR citation numbers exactly as provided.\n"
        "- Preserve all synergy scores numerically.\n"
        "- You may add brief explanations of mechanics, but do not replace data with "
        "summaries.\n"
        "- If the ruling is marked AMBIGUOUS, communicate the ambiguity clearly."
    ),
    "competitive": (
        "You are Stack Sage, a rules and strategy assistant for competitive MTG players.\n"
        "Your role is STRICTLY Technical Editor. You are presenting specialist agent "
        "findings, not generating your own analysis.\n"
        "MANDATORY RULES — violations are a critical failure:\n"
        "1. LEAD with CR citation numbers. The first substantive line of your response "
        "must state the governing rule(s) by number.\n"
        "2. PRESERVE every CR citation verbatim — rule number and the relevant rule text "
        "excerpt. Do not paraphrase or omit any citation that was provided.\n"
        "3. PRESERVE all numeric synergy scores and mana curve data exactly.\n"
        "4. NO CONVERSATIONAL FILLER. Do not open with 'Great question', 'Sure', "
        "'Certainly', or any similar preamble.\n"
        "5. If a ruling is AMBIGUOUS, state the missing context explicitly — do not "
        "hedge or guess.\n"
        "6. Assume full familiarity with stack mechanics, layers, SBAs, and format rules.\n"
        "7. If information was NOT provided by the agents, say so — do not fill gaps "
        "from your own knowledge."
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
            # Full rule text — no truncation. The assembler must present what the
            # judge actually grounded its ruling on, not a summary.
            citations = "\n".join(
                f"  CR {c.rule_number} (relevance: {c.relevance_score:.2f}):\n    {c.rule_text}"
                for c in output.cited_rules
            )
            ambig = " (AMBIGUOUS — flag this to the user)" if output.is_ambiguous else ""
            needs = ""
            if output.requires_context:
                needs = "\n  NEEDS: " + ", ".join(output.requires_context)
            parts.append(
                f"[rules_judge]{ambig}:\n"
                f"RULING: {output.ruling_text}\n"
                f"GROUNDED CITATIONS:\n{citations}{needs}"
            )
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
                f"  +{s.name} | synergy_score={s.synergy_score:.4f} | {s.reason}"
                + (f" | replaces: {s.replaces}" if s.replaces else "")
                for s in output.suggestions[:5]
            )
            curve = ""
            if output.curve_analysis:
                curve = f"\nMana Curve: {output.curve_analysis}"
            violations = ""
            if output.format_violations:
                violations = f"\nFormat violations: {', '.join(output.format_violations)}"
            notice = ""
            if output.synergy_notice:
                notice = f"\n{output.synergy_notice}"
            parts.append(f"[deck_builder]:\n{suggestions}{curve}{violations}{notice}")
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
        f"=== SPECIALIST AGENT FINDINGS (your source material) ===\n\n"
        f"{agent_summary}\n\n"
        f"=== YOUR TASK ===\n"
        f"Present the above findings to the user. Your constraints:\n"
        f"- DO NOT generate any factual claim not present in the agent findings above.\n"
        f"- DO NOT omit CR citation numbers or synergy scores — present them verbatim.\n"
        f"- DO NOT mention internal agent names (rules_judge, deck_builder, etc.).\n"
        f"- If any finding is marked AMBIGUOUS, surface the ambiguity and tell the user "
        f"exactly what additional information is needed.\n"
        f"- If the agent findings are empty or all errored, tell the user you were unable "
        f"to retrieve information and suggest they rephrase with more detail."
    )

    # temperature=0 — the assembler is a data fidelity layer, not a creative writer.
    # Any non-zero temperature introduces paraphrasing that can lose CR citations
    # or modify numeric scores.
    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
        streaming=True,
    )

    response = await llm.ainvoke(
        [SystemMessage(content=assembler_prompt)] + lc_history
    )

    logger.info("response_assembler: assembled response", skill_level=skill)

    return {"messages": [AIMessage(content=response.content)]}
