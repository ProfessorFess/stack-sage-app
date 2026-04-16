"""
profile_loader node — first node in every graph run.
Loads the user's profile, preferred formats, and active deck from Postgres.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from stack_sage.core.logging import get_logger
from stack_sage.db.models import Deck, User, UserPreferences
from stack_sage.db.session import get_session_factory
from stack_sage.graph.state import DeckEntry, StackSageState, UserProfile

logger = get_logger(__name__)


async def profile_loader(state: StackSageState) -> dict:
    user_id = uuid.UUID(state["user_id"])
    factory = get_session_factory()

    async with factory() as session:
        # Load user + preferences in one query
        result = await session.execute(
            select(User)
            .options(selectinload(User.preferences), selectinload(User.decks))
            .where(User.id == user_id)
        )
        user = result.scalar_one_or_none()

    if user is None:
        logger.warning("profile_loader: user not found", user_id=str(user_id))
        return {
            "user_profile": None,
            "active_format": None,
            "active_deck": None,
            "available_decks": [],
            "agent_outputs": [],
        }

    prefs = user.preferences
    profile: UserProfile = {
        "user_id": str(user.id),
        "email": user.email,
        "skill_level": user.skill_level.value,
        "preferred_formats": prefs.preferred_formats if prefs else [],
        "building_style": prefs.building_style if prefs else {},
    }

    # Resolve active_format: first preferred format, or None
    active_format: str | None = None
    if prefs and prefs.preferred_formats:
        active_format = prefs.preferred_formats[0]

    # All decks as a lightweight summary — cards are loaded lazily by deck_builder.
    # available_decks lets deck_builder resolve a named deck without an extra query.
    available_decks: list[dict] = [
        {
            "deck_id": str(d.id),
            "name": d.name,
            "format": d.format.value,
        }
        for d in (user.decks or [])
    ]

    # active_deck: most recently updated deck, used as default when no specific
    # deck is mentioned by the user.
    active_deck: DeckEntry | None = None
    if user.decks:
        deck: Deck = sorted(user.decks, key=lambda d: d.updated_at, reverse=True)[0]
        active_deck = {
            "deck_id": str(deck.id),
            "name": deck.name,
            "format": deck.format.value,
            "cards": [],
        }

    logger.info(
        "profile_loader: profile loaded",
        user_id=str(user_id),
        skill_level=profile["skill_level"],
        active_format=active_format,
        deck_count=len(available_decks),
    )

    return {
        "user_profile": profile,
        "active_format": active_format,
        "active_deck": active_deck,
        "available_decks": available_decks,
        "agent_outputs": [],  # reset per turn — no reducer accumulation
    }
