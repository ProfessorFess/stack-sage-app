"""
stack_sage_agent node — single tool-calling agent.

Replaces the entire multi-agent graph (supervisor + 4 sub-agents + assembler)
with one gpt-4o agent that:
1. Receives a system prompt personalised with the user's profile.
2. Reasons over the question using its training knowledge.
3. Calls tools as needed (rules lookup, card search, meta, synergies).
4. Loops until no more tool calls are pending, then returns the final response.

Tool inventory:
  lookup_rules  — exact CR rule lookup by number (reason-then-verify)
  search_rules  — semantic CR search when rule number is unknown
  get_card      — fetch a single card by name from Scryfall
  search_cards  — Scryfall search with optional format filter
  get_meta      — live meta/tier data via Tavily
  get_deck_synergies — embedding-based synergy suggestions for a deck
"""
import asyncio

from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from stack_sage.config import get_settings
from stack_sage.core.logging import get_logger
from stack_sage.graph.state import StackSageState
from stack_sage.tools.rules_tools import lookup_rules, search_rules

logger = get_logger(__name__)

# ── Card tool ─────────────────────────────────────────────────────────────────

@tool
async def get_card(name: str) -> str:
    """
    Fetch a Magic: The Gathering card by name. Tries exact match first,
    then fuzzy match. Returns card text, mana cost, type line, format
    legalities, and current USD prices (non-foil and foil).
    Use this whenever the user asks about a specific card or its price.
    """
    from stack_sage.exceptions import CardNotFoundError
    from stack_sage.tools.scryfall import get_card_by_name

    try:
        card = await get_card_by_name(name)
        parts = [
            f"Name: {card.name}",
            f"Mana cost: {card.mana_cost or '—'}",
            f"Type: {card.type_line or '—'}",
            f"Oracle text: {card.oracle_text or '(no text)'}",
        ]
        price_parts = []
        if card.prices_usd:
            price_parts.append(f"${card.prices_usd}")
        if card.prices_usd_foil:
            price_parts.append(f"${card.prices_usd_foil} foil")
        if price_parts:
            parts.append(f"Price (USD): {', '.join(price_parts)}")
        legal_formats = [fmt for fmt, status in (card.legalities or {}).items() if status == "legal"]
        if legal_formats:
            parts.append(f"Legal in: {', '.join(sorted(legal_formats))}")
        return "\n".join(parts)
    except CardNotFoundError:
        return f"Card not found: {name}"
    except Exception as exc:
        logger.warning("get_card: failed", name=name, error=str(exc))
        return f"Error fetching card '{name}': {exc}"


# ── Card search tool ───────────────────────────────────────────────────────────

@tool
async def search_cards(query: str, format_filter: str | None = None) -> str:
    """
    Search for Magic: The Gathering cards using Scryfall query syntax.
    Optionally filter by format (e.g. "standard", "pioneer", "commander").
    Returns up to 20 matching cards with their oracle text and legalities.
    Use this to check format legality, find cards by keyword, or explore options.
    """
    from stack_sage.tools.scryfall import search_cards as _search

    try:
        cards = await _search(query, format_filter=format_filter)
        if not cards:
            return f"No cards found for query: {query}"
        lines = []
        for c in cards:
            legal_formats = [fmt for fmt, status in (c.legalities or {}).items() if status == "legal"]
            price = f"${c.prices_usd}" if c.prices_usd else "price unknown"
            lines.append(
                f"{c.name} [{c.mana_cost or '—'}] — {c.type_line or '—'}\n"
                f"  {c.oracle_text or '(no text)'}\n"
                f"  USD: {price} | Legal in: {', '.join(sorted(legal_formats)) or 'none'}"
            )
        return "\n\n".join(lines)
    except Exception as exc:
        logger.warning("search_cards: failed", query=query, error=str(exc))
        return f"Error searching cards: {exc}"


# ── Meta tool ─────────────────────────────────────────────────────────────────

@tool
async def get_meta(format: str, question: str) -> str:
    """
    Look up current meta/tier/matchup information for a Magic: The Gathering
    format. Use this for questions about the current meta, top decks, tier
    lists, archetype performance, or card prevalence in a format.
    """
    from stack_sage.tools.meta_lookup import tavily_meta_search

    results = await tavily_meta_search(question=question, format=format)
    if not results:
        return "No meta data found."
    parts = []
    for r in results[:4]:
        parts.append(f"[{r.get('title', 'Result')}]\n{r.get('content', '')}")
    return "\n\n---\n\n".join(parts)


# ── Deck synergy tool ─────────────────────────────────────────────────────────

@tool
async def get_deck_synergies(deck_id: str) -> str:
    """
    Find cards that synergise with an existing deck using embedding similarity.
    Provide the deck's UUID. Returns up to 15 suggested cards with synergy scores.
    Use this when the user wants deck building suggestions or synergy analysis.
    """
    import uuid

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from stack_sage.db.session import get_session_factory
    from stack_sage.tools.synergy_scorer import find_synergies

    try:
        deck_uuid = uuid.UUID(deck_id)
    except ValueError:
        return f"Invalid deck ID: {deck_id}"

    try:
        from stack_sage.db.models.deck import Deck

        factory = get_session_factory()
        async with factory() as session:
            result = await session.execute(
                select(Deck)
                .options(selectinload(Deck.deck_cards))
                .where(Deck.id == deck_uuid)
            )
            deck = result.scalar_one_or_none()

        if deck is None:
            return f"Deck {deck_id} not found."

        seed_ids = [dc.scryfall_id for dc in (deck.deck_cards or [])]
        exclude_ids = set(seed_ids)
        format_filter = deck.format.value if deck.format else None

        synergies = await find_synergies(
            seed_card_ids=seed_ids,
            exclude_ids=exclude_ids,
            format_filter=format_filter,
            k=15,
        )

        if isinstance(synergies, str):
            return synergies  # SYNERGY_UNAVAILABLE_SENTINEL

        if not synergies:
            return "No synergy suggestions found for this deck."

        lines = [f"Synergy suggestions for '{deck.name}' ({format_filter or 'any format'}):"]
        for s in synergies:
            lines.append(f"  • {s.name} (score: {s.synergy_score:.2f}) — {s.reason}")
        return "\n".join(lines)

    except Exception as exc:
        logger.warning("get_deck_synergies: failed", deck_id=deck_id, error=str(exc))
        return f"Error fetching synergies: {exc}"


# ── Tool registry ─────────────────────────────────────────────────────────────

ALL_TOOLS = [lookup_rules, search_rules, get_card, search_cards, get_meta, get_deck_synergies]

_TOOL_MAP = {t.name: t for t in ALL_TOOLS}


# ── System prompt builder ─────────────────────────────────────────────────────

def _build_system_prompt(state: StackSageState) -> str:
    profile = state.get("user_profile") or {}
    formats = profile.get("preferred_formats") or []
    active_deck = state.get("active_deck")
    available_decks = state.get("available_decks") or []

    deck_summary = "None"
    if active_deck:
        deck_summary = f"{active_deck['name']} ({active_deck['format']})"
        if available_decks and len(available_decks) > 1:
            other = [d["name"] for d in available_decks if d["deck_id"] != active_deck["deck_id"]]
            if other:
                deck_summary += f"; other decks: {', '.join(other[:4])}"

    return f"""\
You are Stack Sage, an expert Magic: The Gathering assistant.

User profile:
- Preferred formats: {', '.join(formats) if formats else 'not specified'}
- Active deck: {deck_summary}

A downstream formatter splits your reply into a short answer, structured
citations, and a separate reasoning block. Write your response as a complete
draft with your full reasoning — the formatter will condense it. Include
every CR rule number and card name that backs your answer so citations can
be extracted cleanly.

RULES QUESTIONS — follow this process exactly:
1. Reason from your knowledge of the Comprehensive Rules. Identify the specific
   CR rule numbers that govern the interaction (e.g., CR 613.7, CR 702.15b).
2. Call lookup_rules([...]) with those numbers to retrieve the current verified
   rule text from the database.
3. If you're unsure which rules apply, call search_rules(query) first to find
   relevant passages by semantic search.
4. Ground your ruling in the retrieved text. Cite rule numbers in your response.
5. Never invent rule text — if a rule isn't in the database, say so.

META / ARCHETYPE / PRICE QUESTIONS — follow this process exactly:
Your training knowledge of the competitive meta is stale. Archetype tier lists,
dominant decks, and card prices change month-to-month. You MUST NOT answer from
memory for any question that touches:
  - current meta, tier lists, or "what's the best deck in <format>"
  - specific archetypes, their composition, or whether an archetype is "real"
    (if the user names an archetype you don't recognise, that is a signal your
    training is out of date, NOT that the archetype doesn't exist — verify)
  - card prices, "most expensive cards", or budget/upgrade questions
  - tournament results, recent bannings, or format health

Process:
1. Call get_meta(format, question) to retrieve current archetype and meta data
   from authoritative sources. Do this BEFORE forming an opinion on whether an
   archetype exists or what it contains.
2. If specific card prices are relevant, call get_card(name) for each card —
   prices_usd is returned alongside the card text.
3. Ground your answer in the retrieved data. Cite the archetype name and the
   cards by name in your response.

For other questions, use the available tools:
- get_card(name): look up any specific card (includes USD price)
- search_cards(query, format_filter): find cards, check legality, explore options
- get_meta(format, question): current meta, tier lists, matchup data, archetypes
- get_deck_synergies(deck_id): synergy-based card suggestions for a deck

Deck edits (adding/removing cards) are done through the deck UI, not chat.
Tell the user what to add and they can confirm via the interface.\
"""


# ── Tool executor ─────────────────────────────────────────────────────────────

async def _execute_tool_calls(tool_calls: list) -> list[ToolMessage]:
    """Run all tool calls concurrently and return ToolMessages."""
    async def _run_one(tc) -> ToolMessage:
        tool_name = tc["name"]
        tool_args = tc["args"]
        tool_call_id = tc["id"]

        tool_fn = _TOOL_MAP.get(tool_name)
        if tool_fn is None:
            return ToolMessage(
                content=f"Unknown tool: {tool_name}",
                tool_call_id=tool_call_id,
            )

        try:
            result = await tool_fn.ainvoke(tool_args)
            content = str(result) if not isinstance(result, str) else result
        except Exception as exc:
            logger.warning("tool_call: failed", tool=tool_name, error=str(exc))
            content = f"Tool error ({tool_name}): {exc}"

        logger.info("tool_call: complete", tool=tool_name)
        return ToolMessage(content=content, tool_call_id=tool_call_id)

    return list(await asyncio.gather(*[_run_one(tc) for tc in tool_calls]))


# ── Agent node ────────────────────────────────────────────────────────────────

async def stack_sage_agent(state: StackSageState) -> dict:
    settings = get_settings()
    llm = ChatOpenAI(
        model=settings.OPENAI_HEAVY_MODEL,
        temperature=0.1,
        openai_api_key=settings.OPENAI_API_KEY,
    )
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    system_msg = SystemMessage(content=_build_system_prompt(state))
    messages = [system_msg] + list(state["messages"])

    iterations = 0
    max_iterations = 10  # safety guard against runaway tool loops

    while iterations < max_iterations:
        response = await llm_with_tools.ainvoke(messages)
        messages.append(response)
        iterations += 1

        if not response.tool_calls:
            break

        logger.info(
            "stack_sage_agent: tool calls",
            iteration=iterations,
            tools=[tc["name"] for tc in response.tool_calls],
        )

        tool_results = await _execute_tool_calls(response.tool_calls)
        messages.extend(tool_results)

    if iterations >= max_iterations:
        logger.warning("stack_sage_agent: max iterations reached", iterations=iterations)

    logger.info(
        "stack_sage_agent: done",
        total_iterations=iterations,
        has_tool_calls=bool(response.tool_calls),
    )

    return {"messages": [response]}
