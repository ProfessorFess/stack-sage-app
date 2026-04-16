"""
profile_writer node — persists state changes after each successful turn.

Writes:
- Inferred skill level adjustments
- Format preference updates inferred from active_format
"""
import uuid

from langchain_core.messages import HumanMessage
from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from stack_sage.core.logging import get_logger
from stack_sage.db.models import User, UserPreferences
from stack_sage.db.session import get_session_factory
from stack_sage.graph.state import StackSageState

logger = get_logger(__name__)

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
        return {"user_profile": None}

    user_id = uuid.UUID(profile["user_id"])
    factory = get_session_factory()

    updates_applied: list[str] = []

    async with factory() as session:
        # ── Skill level adjustment ────────────────────────────────────────────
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

        # ── Format preference update ──────────────────────────────────────────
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

    return {"user_profile": profile}
