"""
clarification_gate node — LLM ambiguity classifier.

If the user's message is too ambiguous to route correctly, emits a single
targeted follow-up question and sets is_clarifying=True.
The graph then hits END and the SSE layer emits a ClarificationEvent.
On the next user message (same thread_id), the checkpointer resumes
with the full prior state and is_clarifying is reset to False.
"""
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

_GATE_SYSTEM = """\
You are a routing assistant for Stack Sage, an MTG AI.

You will receive the recent conversation history followed by the user's latest message.
Use the conversation history to understand references like "that deck", "those cards",
"the one you mentioned", etc.

Decide if the latest message has enough context (including from prior turns) to be routed to one of:
- card_search (looking up cards)
- rules_judge (rules questions)
- meta_analysis (tier lists, format info)
- deck_builder (deck improvement)

Respond with EXACTLY ONE of:
1. CLEAR — if the message is specific enough to route (using conversation history if needed)
2. CLARIFY: <one short question> — if the message is genuinely ambiguous even with history

When to ask for clarification:
- "Is this good?" with no deck/card context anywhere in the conversation
- "What should I do?" with no game state anywhere in the conversation
- Very short messages with no MTG context at all

When NOT to ask (always route through):
- Any specific card name mentioned (in this message OR prior messages)
- Any specific rules question
- Any format mentioned (in this message OR prior messages)
- Any deck-related question
- Follow-up questions that reference something from the conversation history

Be conservative — only ask if truly necessary. Most messages should be CLEAR.
"""


async def clarification_gate(state: StackSageState) -> dict:
    count = (state.get("clarification_count") or 0) + 1

    # If resuming after a clarification (user just answered our question), pass through
    if state.get("clarification_q") and not state.get("is_clarifying"):
        logger.debug("clarification_gate: resuming after clarification")
        return {"is_clarifying": False, "clarification_q": None, "clarification_count": count}

    # Circuit-breaker: if we've already asked once, stop suspending the graph and
    # let the assembler do its best with whatever context is available.
    if count > 1:
        logger.info(
            "clarification_gate: circuit-break — routing to assembler after repeated ambiguity",
            clarification_count=count,
        )
        return {"is_clarifying": False, "clarification_q": None, "clarification_count": count}

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    if not last_human or len(last_human.strip()) < 3:
        return {
            "is_clarifying": True,
            "clarification_count": count,
            "clarification_q": "What would you like help with? You can ask about cards, rules, deck building, or the current meta.",
        }

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    # Build the message list: system prompt + recent history + current message.
    # Use up to 6 prior messages so the gate can resolve references like "that deck".
    prior_messages = state["messages"][:-1][-6:]
    lc_messages: list = [SystemMessage(content=_GATE_SYSTEM)]
    for msg in prior_messages:
        if isinstance(msg, HumanMessage):
            lc_messages.append(HumanMessage(content=msg.content))
        elif isinstance(msg, AIMessage):
            lc_messages.append(AIMessage(content=msg.content))
    lc_messages.append(HumanMessage(content=last_human))

    response = await llm.ainvoke(lc_messages)
    raw = response.content.strip()

    if raw.upper().startswith("CLEAR"):
        logger.debug("clarification_gate: message is clear")
        return {"is_clarifying": False, "clarification_q": None, "clarification_count": count}

    if raw.upper().startswith("CLARIFY:"):
        question = raw[len("CLARIFY:"):].strip()
        logger.info("clarification_gate: asking for clarification", question=question)
        return {"is_clarifying": True, "clarification_q": question, "clarification_count": count}

    # Ambiguous LLM output — default to passing through
    logger.warning("clarification_gate: unexpected response, passing through", raw=raw)
    return {"is_clarifying": False, "clarification_q": None, "clarification_count": count}
