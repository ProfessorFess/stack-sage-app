"""
rules_judge_agent node — CR RAG pipeline.

1. Retrieve top-5 relevant CR passages via pgvector similarity search.
2. Build a structured reasoning prompt (card text + passages).
3. LLM produces a ruling with explicit CR citations.
4. Flags is_ambiguous if the ruling requires game state context.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.exceptions import EmbeddingError
from stack_sage.graph.outputs import RulesJudgingResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.cr_search import search_rules

logger = get_logger(__name__)

_JUDGE_SYSTEM = """\
You are a certified Magic: The Gathering rules judge with deep knowledge of the \
Comprehensive Rules (CR).

You will be given:
1. The user's rules question
2. Relevant CR passages retrieved by semantic search

Your task:
- Answer the rules question precisely, citing the relevant CR section(s) by number.
- If the answer depends on game state (whose turn, what's on the stack, etc.) that \
  was not provided, set AMBIGUOUS: YES and list what context you need.
- Do not guess — if the rules are genuinely unclear or the interaction involves \
  a known judging exception, say so explicitly.

Format your response:
RULING: <your ruling in plain language>
CR CITATIONS: <comma-separated list of rule numbers you relied on>
AMBIGUOUS: YES | NO
NEEDS CONTEXT: <if AMBIGUOUS=YES, list what information is missing>
"""


async def rules_judge_agent(state: StackSageState) -> dict:
    settings = get_settings()

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    # Step 1: Retrieve relevant CR passages
    prior = state.get("agent_outputs", [])

    try:
        citations = await search_rules(last_human, k=5)
    except EmbeddingError as exc:
        logger.error("rules_judge: embedding failed", error=str(exc))
        result = RulesJudgingResult(error=f"Embedding error: {exc}")
        return {"agent_outputs": prior + [result]}

    if not citations:
        result = RulesJudgingResult(
            ruling_text="No relevant rules found in the CR corpus.",
            is_ambiguous=False,
        )
        return {"agent_outputs": prior + [result]}

    # Step 2: Build context block
    cr_context = "\n\n".join(
        f"CR {c.rule_number} (relevance: {c.relevance_score:.2f}):\n{c.rule_text}"
        for c in citations
    )

    # Step 3: LLM ruling
    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    response = await llm.ainvoke(
        [
            SystemMessage(content=_JUDGE_SYSTEM),
            HumanMessage(
                content=(
                    f"RULES QUESTION:\n{last_human}\n\n"
                    f"RELEVANT CR PASSAGES:\n{cr_context}"
                )
            ),
        ]
    )

    raw = response.content

    # Step 4: Parse structured output
    ruling_text = ""
    is_ambiguous = False
    requires_context: list[str] = []

    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("RULING:"):
            ruling_text = line[len("RULING:"):].strip()
        elif line.startswith("AMBIGUOUS:"):
            is_ambiguous = "YES" in line.upper()
        elif line.startswith("NEEDS CONTEXT:"):
            needs = line[len("NEEDS CONTEXT:"):].strip()
            requires_context = [c.strip() for c in needs.split(",") if c.strip()]

    if not ruling_text:
        ruling_text = raw  # fallback: return full response

    logger.info(
        "rules_judge: ruling produced",
        is_ambiguous=is_ambiguous,
        citations=[c.rule_number for c in citations],
    )

    result = RulesJudgingResult(
        ruling_text=ruling_text,
        cited_rules=citations,
        is_ambiguous=is_ambiguous,
        requires_context=requires_context,
    )
    return {"agent_outputs": prior + [result]}
