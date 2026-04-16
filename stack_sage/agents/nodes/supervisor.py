"""
supervisor_agent node — intent classifier, router, and query decomposer.

Single LLM call that produces:
  - route_targets  : which agents to invoke
  - sub_queries    : a focused sub-query for each agent (stripped of
                     irrelevant context from other domains)
  - mentioned_deck : deck name extracted from the message, if any

Decomposing here — rather than in a separate node — avoids an extra LLM
round-trip while keeping the supervisor as the sole routing authority.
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
YOUR ONLY JOB IS TO CLASSIFY, ROUTE, AND DECOMPOSE. DO NOT ANSWER THE QUESTION YOURSELF.

You will receive the recent conversation history followed by the user's latest message.
Use the conversation history to resolve follow-up references like "that deck",
"those cards", "the format you mentioned", etc.

── STEP 1: CLASSIFY ──────────────────────────────────────────────────────────
Choose one or more routing targets:
  card_search   : looking up specific cards, printing variants, card text, legality
  rules_judge   : rules questions, layers, the stack, interactions between permanents
  meta_analysis : tier lists, format health, best decks, matchup data
  deck_builder  : improving a deck, adding/removing cards, synergy, mana curve

MANDATORY routing rules (apply in ORDER — first match wins):

0. CARD IDENTITY QUESTIONS → card_search ONLY (never rules_judge alone):
   Any question whose primary intent is "what is this card / what does it do" must
   route to card_search. Signal phrases: "what is [card]", "what does [card] do",
   "show me [card]", "tell me about [card]", "look up [card]", "[card] card text",
   "what are [card]'s abilities", "[card] oracle text". These need Scryfall lookup,
   NOT Comprehensive Rules consultation. If the user also asks how the card interacts
   with another card or a rule, include rules_judge additionally — but card_search
   is always required when a card's identity is being asked about.

1. Route to rules_judge if ANY of the following are present (and the question is NOT
   a pure card identity lookup covered by rule 0):
   - Two or more specific permanents interacting with each other
   - Mention of layers, continuous effects, timestamps, or dependencies
   - State-Based Actions: legend rule, planeswalker rule, deathtouch, lethal damage,
     0-toughness, tokens leaving play
   - A continuous effect changing what a permanent IS during gameplay (e.g. "Blood Moon
     makes my land lose its abilities — what is my Urborg now?"). NOTE: "what is
     [card name]?" without gameplay context is a card identity question (rule 0),
     not a layer question.
   - Any phrasing: "what happens when", "does X apply", "is this legal on the stack",
     "does this trigger", "can I respond", "priority", "in response", "resolve"
2. When rules_judge is warranted AND specific card names need text lookup, also
   include card_search.
3. Default to card_search (not rules_judge) when the message contains a specific
   card name and the intent is unclear — card text is almost always needed.

── STEP 2: DECOMPOSE ─────────────────────────────────────────────────────────
For EACH selected target, write a focused sub_query containing ONLY the
information that agent needs — strip out all context belonging to other domains.

Sub-query guidelines per target:
  rules_judge   : Include card names involved, the specific interaction or rule
                  category (layers, SBAs, replacement effects, etc.), and the
                  format. Omit meta trends, deck optimization, card prices.
  meta_analysis : Include the format, archetype/card names, and the strategic
                  question (tier, matchup, win rate). Omit rules questions,
                  deck building requests.
  deck_builder  : Include the deck name or archetype, specific card(s) being
                  considered, and the optimization question (synergy, curve,
                  sideboard). Omit rules interactions, meta tier lists.
  card_search   : Include only the card names or properties to look up.

── STEP 3: EXTRACT DECK NAME ─────────────────────────────────────────────────
If the user mentions a specific deck by name (e.g. "my Yawgmoth deck",
"my Merfolk list", "my Pioneer Azorius control"), extract just the deck name
(e.g. "yawgmoth", "merfolk", "azorius control"). If no specific deck is
mentioned, set mentioned_deck to null.

── OUTPUT FORMAT ─────────────────────────────────────────────────────────────
Respond with ONLY valid JSON matching this exact schema — no prose, no markdown:
{
  "route_targets": ["<target>", ...],
  "sub_queries": {
    "<target>": "<focused sub-query for this agent>",
    ...
  },
  "mentioned_deck": "<deck name or null>"
}

Examples:
{"route_targets":["rules_judge"],"sub_queries":{"rules_judge":"Does Emrakul, the Aeons Torn have protection from colored spells? What does protection prevent?"},"mentioned_deck":null}
{"route_targets":["rules_judge","card_search"],"sub_queries":{"rules_judge":"Layer 4 type-changing: does Blood Moon affect Urborg, Tomb of Yawgmoth before or after Urborg's own ability applies? Layer dependency CR 613.8.","card_search":"Blood Moon oracle text, Urborg Tomb of Yawgmoth oracle text"},"mentioned_deck":null}
{"route_targets":["deck_builder","meta_analysis"],"sub_queries":{"deck_builder":"Modern Yawgmoth deck: should Haywire Mite move mainboard? Synergy with Yawgmoth, Thran Physician as centroid.","meta_analysis":"How does Elesh Norn Mother of Machines affect the Yawgmoth Young Wolf loop win condition in Modern meta?"},"mentioned_deck":"yawgmoth"}
"""


async def supervisor_agent(state: StackSageState) -> dict:
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_FAST_MODEL,
        temperature=0,
        openai_api_key=settings.OPENAI_API_KEY,
    )

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    format_hint = ""
    if state.get("active_format"):
        format_hint = f"\nThe user is currently playing {state['active_format']}."

    prior_messages = state["messages"][:-1][-6:]
    lc_messages: list = [SystemMessage(content=_SYSTEM_PROMPT + format_hint)]
    for msg in prior_messages:
        if isinstance(msg, HumanMessage):
            lc_messages.append(HumanMessage(content=msg.content))
        elif isinstance(msg, AIMessage):
            lc_messages.append(AIMessage(content=msg.content))
    lc_messages.append(HumanMessage(content=last_human))

    response = await llm.ainvoke(lc_messages)

    valid_targets = {"card_search", "rules_judge", "meta_analysis", "deck_builder"}
    targets: list[str] = []
    sub_queries: dict[str, str] = {}
    mentioned_deck: str | None = None

    try:
        raw = response.content.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1].strip()
            if raw.startswith("json"):
                raw = raw[4:].strip()

        parsed = json.loads(raw)

        # Support both the new object format and the old array format gracefully
        if isinstance(parsed, list):
            targets = [t for t in parsed if t in valid_targets]
        elif isinstance(parsed, dict):
            targets = [t for t in parsed.get("route_targets", []) if t in valid_targets]
            raw_sub = parsed.get("sub_queries", {})
            sub_queries = {k: v for k, v in raw_sub.items() if k in valid_targets and isinstance(v, str)}
            mentioned_deck = parsed.get("mentioned_deck") or None

        if not targets:
            targets = ["rules_judge"]

    except (json.JSONDecodeError, ValueError, AttributeError):
        logger.warning("supervisor: failed to parse LLM response", raw=response.content)
        targets = ["rules_judge"]

    logger.info(
        "supervisor: routed",
        targets=targets,
        sub_query_keys=list(sub_queries.keys()),
        mentioned_deck=mentioned_deck,
    )
    return {
        "route_targets": targets,
        "sub_queries": sub_queries,
        "mentioned_deck": mentioned_deck,
    }
