"""
CR search query planner.

Takes a rules question and returns 4-6 targeted search strings for pgvector
retrieval. Uses gpt-4o-mini's structural knowledge of the Comprehensive Rules
to select section numbers and varied vocabulary, replacing all hardcoded
_COMPLEX_KEYWORDS / _LAYER_EXPANSIONS heuristics.

Falls back to [query] on any failure (API error, JSON parse, empty result).
"""
import json

from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger

logger = get_logger(__name__)

_PLANNER_PROMPT = """\
You are a Magic: The Gathering Comprehensive Rules search expert.

Task: Generate 4-6 search strings to retrieve relevant passages from a pgvector
semantic similarity database of CR rules. You are NOT answering the question —
you are writing queries that semantically match rule texts.

CR STRUCTURE — the sub-rules you'll need most often:
100-199: Game Concepts (objects, zones, game state)
300-399: Card Types  302: creatures  305: lands (305.6: basic land mana abilities)
500-599: Turn Structure  508: declare attackers  509: declare blockers
600-699: Spells, Abilities, Effects
  603: triggered abilities
    603.2g: trigger event must actually occur  603.6a: enters-the-battlefield triggers
  604: static abilities create continuous effects while the permanent is on battlefield
  613: layer system for continuous effects
    613.1d: layer 4 — type-changing effects  613.1f: layer 6 — ability-adding/removing
    613.7: effects applied in order by timestamp within a layer
    613.8: dependency between effects overrides timestamp order
  614: replacement effects ("instead")  615: prevention effects
700-799: Keywords  702: keyword abilities

TWO RULES FOR EVERY SEARCH STRING:
1. Never include card names — CR rules use only rules language, never card names.
   Card names pull embeddings away from rule text and dramatically lower similarity.
   Good: "static ability continuous effect prevents triggered abilities CR 604"
   Bad:  "Torpor Orb static ability prevents triggered abilities" (card name hurts score)

2. Paraphrase the target rule's own vocabulary, not the player's question.
   Good: "effects applied order within layer timestamp CR 613.7"
   Bad:  "which goes first" or "timestamp order"

FOR EACH EFFECT IN THE QUESTION, identify its type and generate 1-2 searches.
Apply ONLY the cases that match — do not apply all cases to every question.
Aim for 4-6 strings total.

  (A) CHARACTERISTIC-MODIFYING: static/continuous effect that sets or changes a
      characteristic (type, subtype, color, abilities, P/T). Examples: "lands are
      Mountains", "creatures get +2/+2", "creatures lose all abilities".
      NOTE: "Can X tap for Y mana?" or "Does X have ability Y?" are case (A) questions
      — answer them by finding what effects modify X's characteristics. Do NOT
      treat them as case (C) suppression.
      → Search CR 604 + the specific layer: 613.1d (types), 613.1f (abilities), 613.1g (P/T)
      → If TWO effects each modify the SAME characteristic on the same object,
        ALSO search 613.7 (timestamp) and 613.8 (dependency)

  (B) REPLACEMENT: event is redirected using the word "instead", or "as [permanent]
      enters the battlefield". Does NOT include characteristic changes like (A).
      → Search CR 614

  (C) SUPPRESSION: static ability that prevents a game event from occurring at all
      ("don't cause abilities to trigger", "can't be countered", "damage can't be
      prevented"). Different from (A): no characteristic changes; the event is blocked.
      → Search CR 604 + CR 603.2g (use: "ability triggers only if its trigger event
        actually occurs" — mirrors the rule text for high similarity)
      → If ETB triggers suppressed: ALSO search CR 603.6a (ETB triggered ability)
      → Do NOT search 613.7 or 613.8

  (D) TRIGGERED ABILITY TIMING: question about when/whether a trigger resolves
      (priority, ordering on the stack, trigger conditions).
      → Search CR 603 (triggered abilities)

First, write one sentence identifying the effect type(s) (A/B/C/D) in the question.
Then output the JSON array of search strings on the next line.
The JSON array must be the last thing you output.

RULES QUESTION:
PLACEHOLDER_QUERY"""


async def plan_cr_searches(query: str) -> list[str]:
    """
    Return 4-6 targeted pgvector search strings for the given rules question.

    Uses gpt-4o-mini's structural knowledge of the CR to pick section numbers
    and vary vocabulary across queries. Falls back to [query] on any failure
    so the caller always has at least one search string to execute.
    """
    if not query.strip():
        return [query]

    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    # str.replace instead of .format() — avoids KeyError when query contains
    # MTG mana symbols like {T}, {G}, {2} which look like format placeholders.
    prompt = _PLANNER_PROMPT.replace("PLACEHOLDER_QUERY", query)

    try:
        response = await llm.ainvoke([{"role": "user", "content": prompt}])
        raw = response.content.strip()

        # Strip ```json fences if model adds them despite instructions
        if "```" in raw:
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()

        # Extract JSON array from anywhere in the response — allows a reasoning
        # sentence before the array without breaking the parse.
        start = raw.find("[")
        end = raw.rfind("]") + 1
        if start >= 0 and end > start:
            raw = raw[start:end]

        parsed = json.loads(raw)
        if not isinstance(parsed, list):
            raise ValueError(f"expected list, got {type(parsed).__name__}")

        searches = [str(s).strip() for s in parsed if str(s).strip()]
        if not searches:
            raise ValueError("planner returned empty list")

        logger.info(
            "query_planner: planned searches",
            query=query[:80],
            count=len(searches),
            searches=searches,
        )
        return searches

    except Exception as exc:
        logger.warning(
            "query_planner: fallback to raw query",
            query=query[:80],
            error=str(exc),
        )
        return [query]
