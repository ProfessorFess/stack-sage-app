"""
deck_builder_agent node — synergy scoring + mana curve analysis.
"""
import uuid
from collections import Counter

from langchain_core.messages import HumanMessage
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from stack_sage.core.logging import get_logger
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


async def deck_builder_agent(state: StackSageState) -> dict:
    active_deck = state.get("active_deck")
    active_format = state.get("active_format")

    prior = state.get("agent_outputs", [])

    if not active_deck:
        result = DeckSuggestionResult(
            error="No active deck found. Please specify which deck to work on."
        )
        return {"agent_outputs": prior + [result]}

    # Load full deck with cards from DB
    deck_id = active_deck["deck_id"]
    factory = get_session_factory()
    async with factory() as session:
        db_result = await session.execute(
            select(Deck)
            .options(selectinload(Deck.cards))
            .where(Deck.id == uuid.UUID(deck_id))
        )
        deck = db_result.scalar_one_or_none()

    if deck is None:
        result = DeckSuggestionResult(error=f"Deck {deck_id} not found in DB")
        return {"agent_outputs": prior + [result]}

    deck_cards = [
        {
            "scryfall_id": c.scryfall_id,
            "card_name": c.card_name,
            "quantity": c.quantity,
            "board": c.board.value,
            "cmc": None,  # loaded from cards table if needed
        }
        for c in deck.cards
    ]

    existing_ids = {c["scryfall_id"] for c in deck_cards}
    seed_ids = [c["scryfall_id"] for c in deck_cards if c["board"] == "main"][:20]

    # Find synergistic suggestions
    suggestions = await find_synergies(
        seed_card_ids=seed_ids,
        exclude_ids=existing_ids,
        format_filter=active_format or deck.format.value,
        k=10,
    )

    # Check format legality of suggestions
    deck_format = active_format or deck.format.value
    format_violations: list[str] = []
    for suggestion in suggestions:
        is_legal = await check_legality(suggestion.name, deck_format)
        if not is_legal:
            format_violations.append(suggestion.name)
    suggestions = [s for s in suggestions if s.name not in format_violations]

    curve = _analyze_curve(deck_cards)

    logger.info(
        "deck_builder: complete",
        deck_id=deck_id,
        suggestions=len(suggestions),
        format_violations=format_violations,
    )

    result = DeckSuggestionResult(
        suggestions=suggestions[:5],
        curve_analysis={"current": curve},
        format_violations=format_violations,
    )
    return {"agent_outputs": prior + [result]}
