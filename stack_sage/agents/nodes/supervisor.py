"""
supervisor_agent node — intent classifier and router.
Uses an LLM call with a strict classification prompt to populate route_targets.
"""
import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

_SYSTEM_PROMPT = """\
You are the routing supervisor for Stack Sage, an MTG AI assistant.

You will receive the recent conversation history followed by the user's latest message.
Use the conversation history to understand follow-up references like "that deck",
"those cards", "the format you mentioned", etc.

Classify the user's latest message into one or more of these routing targets:
- card_search     : looking up specific cards, printing variants, card text, legality
- rules_judge     : rules questions, priority, the stack, interactions between cards
- meta_analysis   : tier lists, format health, best decks, matchup data
- deck_builder    : improving a deck, adding/removing cards, synergy, mana curve

Respond with ONLY a JSON array of the applicable targets, e.g.:
["card_search"]
["rules_judge", "card_search"]
["deck_builder", "meta_analysis"]

Rules:
- Always include at least one target.
- Include multiple targets only if the question genuinely spans domains.
- Use conversation history to resolve ambiguous references before routing.
- Do not explain your reasoning — just the JSON array.
"""


async def supervisor_agent(state: StackSageState) -> dict:
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    # Get the last human message
    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    # Inject active format context if known
    format_hint = ""
    if state.get("active_format"):
        format_hint = f"\nThe user is currently playing {state['active_format']}."

    # Build the message list: system prompt + recent history + current message.
    # Use up to 6 prior messages so routing resolves references like "that deck".
    prior_messages = state["messages"][:-1][-6:]
    lc_messages: list = [SystemMessage(content=_SYSTEM_PROMPT + format_hint)]
    for msg in prior_messages:
        if isinstance(msg, HumanMessage):
            lc_messages.append(HumanMessage(content=msg.content))
        elif isinstance(msg, AIMessage):
            lc_messages.append(AIMessage(content=msg.content))
    lc_messages.append(HumanMessage(content=last_human))

    response = await llm.ainvoke(lc_messages)

    try:
        raw = response.content.strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()
        targets: list[str] = json.loads(raw)
        valid = {"card_search", "rules_judge", "meta_analysis", "deck_builder"}
        targets = [t for t in targets if t in valid]
        if not targets:
            targets = ["card_search"]  # safe fallback
    except (json.JSONDecodeError, ValueError):
        logger.warning("supervisor: failed to parse LLM routing response", raw=response.content)
        targets = ["card_search"]

    logger.info("supervisor: routed", targets=targets)
    return {"route_targets": targets}
