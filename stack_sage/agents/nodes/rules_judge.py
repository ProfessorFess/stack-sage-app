"""
rules_judge_agent node — CR RAG pipeline.

1. Read the focused rules sub-query from state (set by supervisor).
   Falls back to last_human if no sub-query exists (simple queries).
2. Detect query complexity (multiple cards, layer references, SBAs).
3. For complex queries, run multiple targeted CR searches and union results.
   For simple queries, run a single search — no extra round-trips.
4. Build a structured reasoning prompt (card text + full CR passages).
5. LLM produces a ruling constrained to the retrieved passages only.
6. Cross-validate cited rule numbers against retrieved set to block hallucinations.
"""
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.exceptions import EmbeddingError
from stack_sage.graph.outputs import CRCitation, RulesJudgingResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.cr_search import search_rules

logger = get_logger(__name__)

# ── Complexity detection ───────────────────────────────────────────────────────

# Matches explicit layer references: "Layer 4", "layer 6", "layers 4 and 6", etc.
_LAYER_RE = re.compile(r"\blayer\s*\d+\b", re.IGNORECASE)

# Keywords that indicate rules interactions needing multiple CR sections
_COMPLEX_KEYWORDS = frozenset([
    "layer", "continuous effect", "dependency", "sba", "state-based",
    "replacement effect", "characteristic-defining", "timestamp",
    "interaction between", "equipped with", "becomes a",
])

# Rough card-name detector: two or more capitalised words in sequence.
# Used only for complexity scoring, not for authoritative name extraction.
_CARD_NAME_RE = re.compile(r"\b([A-Z][a-z]+(?:\s+(?:of|the|a|an|and|,)?\s*[A-Z][a-z]+)+)\b")


def _is_complex(query: str) -> bool:
    """True if the query warrants multi-query CR retrieval."""
    lower = query.lower()
    if _LAYER_RE.search(query):
        return True
    if any(kw in lower for kw in _COMPLEX_KEYWORDS):
        return True
    card_names = _CARD_NAME_RE.findall(query)
    return len(card_names) >= 3


def _build_sub_searches(query: str) -> list[str]:
    """
    Decompose a complex query into targeted search strings.
    The full sub-query is always first; additional targeted terms follow.
    Capped at 4 total to keep DB round-trips bounded.
    """
    searches = [query]

    # Add one search per explicit layer reference with a rules-flavoured suffix
    for match in _LAYER_RE.finditer(query):
        layer_term = match.group(0)
        searches.append(f"{layer_term} continuous effects characteristic modification")

    # Add card-name-specific searches (up to 2 additional)
    card_names = _CARD_NAME_RE.findall(query)
    for name in card_names[:2]:
        if len(name) > 6:  # skip short common words caught by the regex
            searches.append(f"{name} card type subtype continuous effect")

    return searches[:4]


def _query_is_specific(query: str) -> bool:
    """
    True if the query already contains specific card names AND a format or
    game-state context. Used to choose the right NO_CONTEXT message — we
    should not ask the user to 'provide card names' if they already did.
    """
    formats = {"modern", "standard", "pioneer", "legacy", "vintage", "commander", "pauper"}
    has_format = any(f in query.lower() for f in formats)
    card_names = _CARD_NAME_RE.findall(query)
    return len(card_names) >= 2 or has_format


# ── Prompt ────────────────────────────────────────────────────────────────────

_JUDGE_SYSTEM = """\
You are a Magic: The Gathering rules judge operating under a STRICT SOURCE-GROUNDING \
constraint. You will receive CR passages retrieved from the official Comprehensive \
Rules database. These passages are your ONLY authoritative source.

ZERO-KNOWLEDGE CONSTRAINT — NON-NEGOTIABLE:
- You MUST NOT use any MTG rules knowledge from your training data.
- Every statement in your ruling MUST be traceable to one of the CR passages provided.
- If a rule governing the interaction is NOT present in the provided passages, you MUST
  state: "The specific rule governing this interaction was not found in the retrieved
  passages. Additional context or a manual CR lookup is required."
- NEVER infer, extrapolate, or "fill in" rules from memory. Silence is correct;
  hallucination is a critical failure.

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


# ── Node ──────────────────────────────────────────────────────────────────────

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

    # ── Step 1: CR retrieval ──────────────────────────────────────────────────
    try:
        if _is_complex(query):
            logger.info("rules_judge: complex query detected — multi-query retrieval")
            searches = _build_sub_searches(query)
            seen: dict[str, CRCitation] = {}
            for search_term in searches:
                results = await search_rules(search_term, k=5)
                for c in results:
                    # Keep highest relevance score for each rule number
                    if c.rule_number not in seen or c.relevance_score > seen[c.rule_number].relevance_score:
                        seen[c.rule_number] = c
            citations = sorted(seen.values(), key=lambda c: c.relevance_score, reverse=True)[:8]
            logger.info(
                "rules_judge: multi-query complete",
                searches=len(searches),
                unique_passages=len(citations),
            )
        else:
            citations = await search_rules(query, k=5)

    except EmbeddingError as exc:
        logger.error("rules_judge: embedding failed", error=str(exc))
        result = RulesJudgingResult(error=f"Embedding error: {exc}")
        return {"agent_outputs": prior + [result]}

    # ── Step 2: NO_CONTEXT path ───────────────────────────────────────────────
    if not citations:
        if _query_is_specific(query):
            # User already gave card names / format — don't insult them by asking again.
            ruling_text = (
                "No relevant CR passages were found for this specific interaction in the "
                "indexed corpus. This may mean the exact rule is embedded under a different "
                "section number. Try asking about each card interaction separately, or "
                "verify the CR corpus is fully ingested with `make ingest-cr`."
            )
            requires_context = ["cr_corpus_gap"]
        else:
            ruling_text = (
                "No relevant CR passages were found. Please provide more detail — "
                "include the exact card names, the format, and a description of the "
                "game state."
            )
            requires_context = ["card_names", "format", "game_state"]

        logger.warning(
            "rules_judge: NO_CONTEXT",
            query_specific=_query_is_specific(query),
            query=query[:80],
        )
        result = RulesJudgingResult(
            ruling_text=ruling_text,
            is_ambiguous=True,
            requires_context=requires_context,
        )
        return {"agent_outputs": prior + [result]}

    # ── Step 3: Build full-fidelity context ───────────────────────────────────
    # No truncation — the LLM must see the complete rule text to stay grounded.
    cr_context = "\n\n".join(
        f"[PASSAGE {i + 1}] CR {c.rule_number} (relevance: {c.relevance_score:.2f}):\n{c.rule_text}"
        for i, c in enumerate(citations)
    )

    # ── Step 4: LLM ruling ────────────────────────────────────────────────────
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

    # ── Step 5: Parse structured output ───────────────────────────────────────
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

    # ── Step 6: Cross-validate citations ──────────────────────────────────────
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
        multi_query=_is_complex(query),
    )

    result = RulesJudgingResult(
        ruling_text=ruling_text,
        cited_rules=grounded_citations,
        is_ambiguous=is_ambiguous,
        requires_context=requires_context,
    )
    return {"agent_outputs": prior + [result]}
