"""
profile_writer node — persists state changes after each successful turn.

Writes:
- Deck suggestions confirmed via follow-up message (DeckSuggestionResult write-back)
- Inferred skill level adjustments
- Format preference updates inferred from active_format
"""
import uuid
from collections import Counter

from langchain_core.messages import HumanMessage
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.core.logging import get_logger
from stack_sage.db.models import DeckCard, User, UserPreferences
from stack_sage.db.session import get_session_factory
from stack_sage.graph.outputs import DeckSuggestionResult
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

# Keywords that suggest competitive play
_CONFIRMATION_PHRASES = {
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "confirm", "confirmed",
    "add those", "add them", "do it", "sounds good", "looks good", "go ahead",
    "add those cards", "add the cards", "apply", "apply those", "add suggestions",
    "yes please", "yes add", "add all", "add it",
}


def _is_confirmation(messages: list) -> bool:
    """Return True if the latest human message is a deck suggestion confirmation."""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            text = msg.content.lower().strip().rstrip("!.?")
            # Exact match or contains a confirmation phrase
            if text in _CONFIRMATION_PHRASES:
                return True
            return any(phrase in text for phrase in _CONFIRMATION_PHRASES)
    return False


_COMPETITIVE_SIGNALS = {
    "sideboard", "sideboards", "meta", "tier", "tournament",
    "pro tour", "competitive", "optimize", "win rate", "matchup",
    "fetch land", "fetchland", "dual land",
}
_CASUAL_SIGNALS = {"synergy", "fun", "flavor", "theme", "casual", "kitchen table"}


def _infer_skill_signal(messages: list) -> str | None:
    """Look at recent human messages for skill level signals."""
    text = ""
    for msg in messages[-3:]:
        if isinstance(msg, HumanMessage):
            text += " " + msg.content.lower()

    comp_hits = sum(1 for s in _COMPETITIVE_SIGNALS if s in text)
    casual_hits = sum(1 for s in _CASUAL_SIGNALS if s in text)

    if comp_hits >= 2:
        return "competitive"
    if casual_hits >= 2:
        return "casual"
    return None


async def profile_writer(state: StackSageState) -> dict:
    profile = state.get("user_profile")
    if not profile:
        # Must return at least one state key — LangGraph rejects empty dicts
        return {"user_profile": None}

    user_id = uuid.UUID(profile["user_id"])
    factory = get_session_factory()

    updates_applied: list[str] = []

    async with factory() as session:
        # ── 1. Deck suggestion confirmation write-back ────────────────────────
        # If the user confirmed pending deck suggestions, apply them now.
        pending_suggestions = [
            o for o in state.get("agent_outputs", [])
            if isinstance(o, DeckSuggestionResult) and o.suggestions and not o.error
        ]
        active_deck = state.get("active_deck")

        if pending_suggestions and active_deck and _is_confirmation(state.get("messages", [])):
            deck_id = uuid.UUID(active_deck["deck_id"])
            cards_added: list[str] = []

            for suggestion_result in pending_suggestions:
                for suggestion in suggestion_result.suggestions:
                    if not suggestion.scryfall_id:
                        logger.warning(
                            "profile_writer: suggestion missing scryfall_id, skipping",
                            card=suggestion.name,
                        )
                        continue
                    stmt = pg_insert(DeckCard).values(
                        deck_id=deck_id,
                        scryfall_id=suggestion.scryfall_id,
                        card_name=suggestion.name,
                        quantity=1,
                        board="main",
                    ).on_conflict_do_nothing()
                    await session.execute(stmt)
                    cards_added.append(suggestion.name)

            if cards_added:
                updates_applied.append(f"deck cards added: {', '.join(cards_added)}")
                logger.info(
                    "profile_writer: applied confirmed deck suggestions",
                    deck_id=str(deck_id),
                    cards=cards_added,
                )

        # ── 2. Skill level adjustment ─────────────────────────────────────────
        inferred_skill = _infer_skill_signal(state.get("messages", []))
        current_skill = profile.get("skill_level", "casual")

        skill_ladder = ["new", "casual", "competitive"]
        if inferred_skill and inferred_skill != current_skill:
            current_idx = skill_ladder.index(current_skill)
            inferred_idx = skill_ladder.index(inferred_skill)
            # Only upgrade (never downgrade) skill level automatically
            if inferred_idx > current_idx:
                await session.execute(
                    update(User)
                    .where(User.id == user_id)
                    .values(skill_level=inferred_skill)
                )
                updates_applied.append(f"skill_level → {inferred_skill}")

        # ── 3. Format preference update ───────────────────────────────────────
        active_format = state.get("active_format")
        if active_format:
            preferred = list(profile.get("preferred_formats", []))
            if active_format not in preferred:
                preferred.insert(0, active_format)
                preferred = preferred[:5]  # keep top 5
                await session.execute(
                    update(UserPreferences)
                    .where(UserPreferences.user_id == user_id)
                    .values(preferred_formats=preferred)
                )
                updates_applied.append(f"preferred_formats added: {active_format}")

        await session.commit()

    if updates_applied:
        logger.info("profile_writer: updated profile", updates=updates_applied)
    else:
        logger.debug("profile_writer: no profile changes")

    # Must return at least one state key — LangGraph rejects empty dicts.
    # user_profile is a no-op here (no reducer, same value as already stored).
    return {"user_profile": profile}
