"""
deck_builder_agent node — synergy scoring + mana curve analysis.

Deck resolution order:
  1. If the supervisor extracted a mentioned_deck name, fuzzy-match it against
     available_decks and load that deck.
  2. If no match is found, tell the user they don't have that deck saved.
  3. If no deck was mentioned, fall back to active_deck (most recently updated).
  4. If there is no active_deck at all, ask the user to specify one.

CMC data is fetched via a join against the cards table — DeckCard does not
store CMC directly.
"""
import uuid
from collections import Counter

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from stack_sage.core.logging import get_logger
from stack_sage.db.models import Card as CardModel
from stack_sage.db.models import Deck
from stack_sage.db.session import get_session_factory
from stack_sage.graph.outputs import DeckSuggestionResult
from stack_sage.graph.state import StackSageState
from stack_sage.tools.scryfall import check_legality
from stack_sage.tools.synergy_scorer import find_synergies

logger = get_logger(__name__)


def _analyze_curve(cards: list[dict]) -> dict:
    """Returns mana curve histogram: {cmc_bucket: count}."""
    curve: Counter = Counter()
    for card in cards:
        if card.get("board") == "main":
            cmc = card.get("cmc") or 0
            bucket = min(int(cmc), 7)  # 7+ bucket
            curve[str(bucket)] += card.get("quantity", 1)
    return dict(sorted(curve.items()))


def _resolve_deck_id(
    mentioned_deck: str | None,
    available_decks: list[dict],
    active_deck: dict | None,
) -> tuple[str | None, str | None]:
    """
    Returns (deck_id, error_message).
    deck_id is None and error_message is set when resolution fails.
    """
    if not mentioned_deck:
        if active_deck:
            return active_deck["deck_id"], None
        return None, (
            "No active deck found. Please tell me which deck you'd like to work on, "
            "or import one by pasting your decklist."
        )

    # Fuzzy match: lowercase, strip whitespace
    needle = mentioned_deck.lower().strip()
    for entry in available_decks:
        if needle in entry["name"].lower():
            return entry["deck_id"], None

    # No match — tell the user clearly
    saved_names = ", ".join(f'"{e["name"]}"' for e in available_decks) or "none"
    return None, (
        f"You don't have a deck named \"{mentioned_deck}\" saved. "
        f"Your saved decks are: {saved_names}. "
        f"Would you like to import your {mentioned_deck} deck? "
        f"Paste your decklist and I'll add it to your profile."
    )


async def deck_builder_agent(state: StackSageState) -> dict:
    prior = state.get("agent_outputs", [])

    last_human = ""
    for msg in reversed(state["messages"]):
        if isinstance(msg, HumanMessage):
            last_human = msg.content
            break

    mentioned_deck = state.get("mentioned_deck")
    available_decks = state.get("available_decks") or []
    active_deck = state.get("active_deck")
    active_format = state.get("active_format")

    # ── Step 1: Resolve which deck to use ────────────────────────────────────
    deck_id, error_msg = _resolve_deck_id(mentioned_deck, available_decks, active_deck)
    if error_msg:
        logger.info(
            "deck_builder: deck resolution failed",
            mentioned_deck=mentioned_deck,
            available=[e["name"] for e in available_decks],
        )
        result = DeckSuggestionResult(error=error_msg)
        return {"agent_outputs": prior + [result]}

    # ── Step 2: Load full deck with cards ─────────────────────────────────────
    factory = get_session_factory()
    async with factory() as session:
        db_result = await session.execute(
            select(Deck)
            .options(selectinload(Deck.cards))
            .where(Deck.id == uuid.UUID(deck_id))
        )
        deck = db_result.scalar_one_or_none()

    if deck is None:
        result = DeckSuggestionResult(error=f"Deck {deck_id} not found in database.")
        return {"agent_outputs": prior + [result]}

    # ── Step 3: Fetch CMC from cards table ────────────────────────────────────
    # DeckCard has no cmc column — it must be joined from the cards table.
    scryfall_ids = [c.scryfall_id for c in deck.cards]
    async with factory() as session:
        cmc_rows = await session.execute(
            select(CardModel.scryfall_id, CardModel.cmc)
            .where(CardModel.scryfall_id.in_(scryfall_ids))
        )
        cmc_map: dict[str, float | None] = {
            row.scryfall_id: row.cmc for row in cmc_rows.fetchall()
        }

    deck_cards = [
        {
            "scryfall_id": c.scryfall_id,
            "card_name": c.card_name,
            "quantity": c.quantity,
            "board": c.board.value,
            "cmc": cmc_map.get(c.scryfall_id),
        }
        for c in deck.cards
    ]

    # ── Step 4: Synergy scoring ───────────────────────────────────────────────
    existing_ids = {c["scryfall_id"] for c in deck_cards}
    seed_ids = [c["scryfall_id"] for c in deck_cards if c["board"] == "main"][:20]
    deck_format = active_format or deck.format.value

    synergy_result = await find_synergies(
        seed_card_ids=seed_ids,
        exclude_ids=existing_ids,
        format_filter=deck_format,
        k=10,
    )

    # find_synergies returns SYNERGY_UNAVAILABLE_SENTINEL (str) when embeddings
    # are missing; handle both paths cleanly.
    synergy_notice: str | None = None
    if isinstance(synergy_result, str):
        synergy_notice = synergy_result
        suggestions: list = []
    else:
        suggestions = synergy_result

    # ── Step 5: Legality filter ───────────────────────────────────────────────
    format_violations: list[str] = []
    for suggestion in suggestions:
        if not await check_legality(suggestion.name, deck_format):
            format_violations.append(suggestion.name)
    suggestions = [s for s in suggestions if s.name not in format_violations]

    curve = _analyze_curve(deck_cards)

    logger.info(
        "deck_builder: complete",
        deck_id=deck_id,
        deck_name=deck.name,
        suggestions=len(suggestions),
        format_violations=format_violations,
        synergy_unavailable=synergy_notice is not None,
        curve=curve,
    )

    result = DeckSuggestionResult(
        suggestions=suggestions[:5],
        curve_analysis={"current": curve},
        format_violations=format_violations,
        synergy_notice=synergy_notice,
    )
    return {"agent_outputs": prior + [result]}
