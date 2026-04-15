"""
clarification_gate node — LLM ambiguity classifier.

If the user's message is too ambiguous to route correctly, emits a single
targeted follow-up question and sets is_clarifying=True.
The graph then hits END and the SSE layer emits a ClarificationEvent.
On the next user message (same thread_id), the checkpointer resumes
with the full prior state and is_clarifying is reset to False.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

_GATE_SYSTEM = """\
You are a routing assistant for Stack Sage, an MTG AI.

Decide if the user's message has enough context to be routed to one of:
- card_search (looking up cards)
- rules_judge (rules questions)
- meta_analysis (tier lists, format info)
- deck_builder (deck improvement)

Respond with EXACTLY ONE of:
1. CLEAR — if the message is specific enough to route
2. CLARIFY: <one short question> — if the message is genuinely ambiguous

When to ask for clarification:
- "Is this good?" with no deck/card context
- "What should I do?" with no game state
- Very short messages with no MTG context

When NOT to ask (always route through):
- Any specific card name mentioned
- Any specific rules question
- Any format mentioned
- Any deck-related question

Be conservative — only ask if truly necessary. Most messages should be CLEAR.
"""


async def clarification_gate(state: StackSageState) -> dict:
    # If resuming after a clarification (user just answered our question), pass through
    if state.get("clarification_q") and not state.get("is_clarifying"):
        logger.debug("clarification_gate: resuming after clarification")
        return {"is_clarifying": False, "clarification_q": None}

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    if not last_human or len(last_human.strip()) < 3:
        return {
            "is_clarifying": True,
            "clarification_q": "What would you like help with? You can ask about cards, rules, deck building, or the current meta.",
        }

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=_GATE_SYSTEM),
            HumanMessage(content=last_human),
        ]
    )

    raw = response.content.strip()

    if raw.upper().startswith("CLEAR"):
        logger.debug("clarification_gate: message is clear")
        return {"is_clarifying": False, "clarification_q": None}

    if raw.upper().startswith("CLARIFY:"):
        question = raw[len("CLARIFY:"):].strip()
        logger.info("clarification_gate: asking for clarification", question=question)
        return {"is_clarifying": True, "clarification_q": question}

    # Ambiguous LLM output — default to passing through
    logger.warning("clarification_gate: unexpected response, passing through", raw=raw)
    return {"is_clarifying": False, "clarification_q": None}
