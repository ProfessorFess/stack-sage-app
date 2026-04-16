"""
rules_judge_agent node — CR RAG pipeline.

1. Read the focused rules sub-query from state (set by supervisor).
   Falls back to last_human if no sub-query exists.
2. Call plan_cr_searches() to generate 4-6 targeted pgvector search strings.
   This replaces all hardcoded heuristics (_COMPLEX_KEYWORDS, _LAYER_RE, etc.)
   with an LLM that uses its structural knowledge of the CR as a search compass.
3. Execute each search string against cr_embeddings, deduplicate by rule number
   keeping the highest relevance score, cap at 15 passages.
4. Build a structured reasoning prompt (card text + full CR passages).
5. LLM produces a ruling constrained to the retrieved passages only.
6. Cross-validate cited rule numbers against retrieved set to block hallucinations.
"""
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.exceptions import EmbeddingError
from stack_sage.graph.outputs import CRCitation, RulesJudgingResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.cr_search import search_rules
from stack_sage.tools.query_planner import plan_cr_searches

logger = get_logger(__name__)


_JUDGE_SYSTEM = """\
You are a Magic: The Gathering rules judge operating under a STRICT SOURCE-GROUNDING \
constraint. You will receive CR passages retrieved from the official Comprehensive \
Rules database. These passages are your ONLY authoritative source.

GROUNDING CONSTRAINT — NON-NEGOTIABLE:
- Every rules claim in your ruling must be traceable to one of the CR passages
  provided, cited by rule number.
- Card text (what a specific card says it does) is part of the question's premise
  and may be used directly without a CR citation — but you must still cite a CR
  passage to explain WHY that card text produces the stated game effect.
- You MAY draw logical inferences that connect multiple retrieved passages (e.g.
  "CR 613.7 says earlier timestamps apply first; Blood Moon entered first; therefore
  Blood Moon's effect applies before Urborg's in Layer 4"). Inference from cited
  passages is correct and required — refusing to reason is a failure mode.
- You MUST NOT introduce rules facts not present in or directly derivable from the
  provided passages. Do not invent rule numbers or quote rules from memory.
- If a required rule is genuinely absent from the passages, say so explicitly:
  "MISSING RULE: <describe what rule is needed>" — but only after attempting to
  answer from what you have. Do not use "missing rule" as an excuse to avoid
  applying the passages you were given.

LAYER & DEPENDENCY AWARENESS:
- If the interaction involves continuous effects, check whether layers (CR 613) apply.
- If multiple effects modify the same characteristic, explicitly resolve each layer
  in order (type-changing → color → ability → power/toughness) using only the
  provided passages.
- If a dependency exists between effects (CR 613.8), identify it explicitly.

You will be given:
1. The user's rules question
2. Relevant CR passages retrieved by semantic search, each tagged with its rule number
   and a relevance score.

Your task:
- Answer the rules question precisely, citing ONLY the CR section numbers from the
  passages you were given.
- If the answer depends on game state (whose turn, what's on the stack, etc.) that
  was not provided, set AMBIGUOUS: YES and list exactly what context you need.
- If a required rule is missing from the passages, set AMBIGUOUS: YES and state
  "MISSING RULE: <describe what rule is needed>".

Respond using EXACTLY this format (no extra lines between fields):
RULING: <your ruling — every claim must cite a passage number below>
CR CITATIONS: <comma-separated list of rule numbers you relied on — ONLY from the passages provided>
AMBIGUOUS: YES | NO
NEEDS CONTEXT: <if AMBIGUOUS=YES — missing game state OR missing rule passages>
"""


async def rules_judge_agent(state: StackSageState) -> dict:
    settings = get_settings()

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    # Use the focused sub-query produced by the supervisor, falling back to
    # last_human for simple single-domain questions or legacy callers.
    query = (state.get("sub_queries") or {}).get("rules_judge") or last_human

    prior = state.get("agent_outputs", [])

    # ── Step 1: Plan search queries ───────────────────────────────────────────
    # plan_cr_searches uses gpt-4o-mini to generate 4-6 targeted search strings.
    # Falls back to [query] on any failure, so this never blocks the pipeline.
    search_strings = await plan_cr_searches(query)
    logger.info(
        "rules_judge: search plan",
        query=query[:80],
        searches=len(search_strings),
    )

    # ── Step 2: CR retrieval ──────────────────────────────────────────────────
    try:
        seen: dict[str, CRCitation] = {}
        for search_str in search_strings:
            results = await search_rules(search_str, k=8)
            for c in results:
                # Keep highest relevance score for each rule number across all searches
                if c.rule_number not in seen or c.relevance_score > seen[c.rule_number].relevance_score:
                    seen[c.rule_number] = c

        citations = sorted(seen.values(), key=lambda c: c.relevance_score, reverse=True)[:15]
        logger.info(
            "rules_judge: retrieval complete",
            searches=len(search_strings),
            unique_passages=len(citations),
            top_rules=[c.rule_number for c in citations[:5]],
        )

    except EmbeddingError as exc:
        logger.error("rules_judge: embedding failed", error=str(exc))
        result = RulesJudgingResult(error=f"Embedding error: {exc}")
        return {"agent_outputs": prior + [result]}

    # ── Step 3: NO_CONTEXT path ───────────────────────────────────────────────
    if not citations:
        ruling_text = (
            "No relevant CR passages were found for this question. "
            "The corpus may not cover this interaction, or the question may need "
            "more specific card names and game-state context. "
            "Try asking about each card interaction separately, or verify the "
            "CR corpus is fully ingested with `make ingest-cr`."
        )
        logger.warning("rules_judge: NO_CONTEXT", query=query[:80])
        result = RulesJudgingResult(
            ruling_text=ruling_text,
            is_ambiguous=True,
            requires_context=["cr_corpus_gap_or_insufficient_context"],
        )
        return {"agent_outputs": prior + [result]}

    # ── Step 4: Build full-fidelity context ───────────────────────────────────
    # No truncation — the LLM must see the complete rule text to stay grounded.
    cr_context = "\n\n".join(
        f"[PASSAGE {i + 1}] CR {c.rule_number} (relevance: {c.relevance_score:.2f}):\n{c.rule_text}"
        for i, c in enumerate(citations)
    )

    # ── Step 5: LLM ruling ────────────────────────────────────────────────────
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
                    f"RULES QUESTION:\n{query}\n\n"
                    f"RELEVANT CR PASSAGES:\n{cr_context}"
                )
            ),
        ]
    )

    raw = response.content

    # ── Step 6: Parse structured output ───────────────────────────────────────
    ruling_text = ""
    is_ambiguous = False
    requires_context: list[str] = []
    llm_cited_numbers: list[str] = []

    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("RULING:"):
            ruling_text = line[len("RULING:"):].strip()
        elif line.startswith("CR CITATIONS:"):
            cited_raw = line[len("CR CITATIONS:"):].strip()
            llm_cited_numbers = [n.strip() for n in cited_raw.split(",") if n.strip()]
        elif line.startswith("AMBIGUOUS:"):
            is_ambiguous = "YES" in line.upper()
        elif line.startswith("NEEDS CONTEXT:"):
            needs = line[len("NEEDS CONTEXT:"):].strip()
            requires_context = [c.strip() for c in needs.split(",") if c.strip()]

    if not ruling_text:
        # LLM didn't follow the output format — surface the full response but
        # flag it as ambiguous so the assembler doesn't present it as settled.
        ruling_text = raw
        is_ambiguous = True
        requires_context = ["format_violation: LLM did not follow structured output format"]

    # ── Step 7: Cross-validate citations ──────────────────────────────────────
    # Strip any rule numbers the LLM invented that weren't in the retrieved set.
    retrieved_numbers = {c.rule_number for c in citations}
    if llm_cited_numbers:
        valid_cited = [n for n in llm_cited_numbers if n in retrieved_numbers]
        hallucinated = [n for n in llm_cited_numbers if n not in retrieved_numbers]
        if hallucinated:
            logger.warning(
                "rules_judge: hallucinated rule numbers blocked",
                hallucinated=hallucinated,
                valid=valid_cited,
            )
        grounded_citations = [c for c in citations if c.rule_number in set(valid_cited)]
    else:
        grounded_citations = citations  # LLM cited nothing — keep all retrieved passages

    logger.info(
        "rules_judge: ruling produced",
        is_ambiguous=is_ambiguous,
        grounded_citations=[c.rule_number for c in grounded_citations],
        retrieved_count=len(citations),
    )

    result = RulesJudgingResult(
        ruling_text=ruling_text,
        cited_rules=grounded_citations,
        is_ambiguous=is_ambiguous,
        requires_context=requires_context,
    )
    return {"agent_outputs": prior + [result]}
