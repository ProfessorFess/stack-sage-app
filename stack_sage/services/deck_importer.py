"""
Plain-text deck list parser and importer.

Accepts the common "4 Lightning Bolt" format.
Resolves each card name against Scryfall (cache-first).
Creates Deck + DeckCard rows in one transaction.
"""
from __future__ import annotations

import re
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from stack_sage.core.logging import get_logger
from stack_sage.db.models.deck import CardBoard, Deck, DeckCard, DeckFormat
from stack_sage.exceptions import CardNotFoundError, ScryfallError
from stack_sage.tools.scryfall import get_card_by_name

logger = get_logger(__name__)

# Matches: optional quantity, card name, optional set/collector-number suffix
# Examples: "4 Lightning Bolt", "1x Black Lotus", "Counterspell", "2 Fatal Push (KLD) 68"
_LINE_RE = re.compile(
    r"^(?:(\d+)x?\s+)?(.+?)(?:\s+\([A-Z0-9]+\)(?:\s+\d+)?)?$",
    re.IGNORECASE,
)

_SIDEBOARD_HEADERS = {"sideboard", "sideboard:", "sb:", "sb"}
_COMMANDER_HEADERS = {"commander", "commander:", "cmdr", "cmdr:"}


def _parse_decklist(text: str) -> list[tuple[int, str, CardBoard]]:
    """
    Parse raw decklist text into (quantity, card_name, board) tuples.

    Sections:
    - Lines before the first blank line (or before "Sideboard:") → main
    - Lines after the first blank line → sideboard
    - Lines in a "Commander:" section → commander
    """
    lines = text.splitlines()
    entries: list[tuple[int, str, CardBoard]] = []
    current_board: CardBoard = CardBoard.main
    seen_blank = False

    for raw_line in lines:
        line = raw_line.strip()

        # Blank line transitions main → sideboard
        if not line:
            if not seen_blank and any(
                e[2] == CardBoard.main for e in entries
            ):
                seen_blank = True
                current_board = CardBoard.sideboard
            continue

        # Explicit section headers
        lower = line.lower().rstrip(":")
        if lower in _SIDEBOARD_HEADERS:
            current_board = CardBoard.sideboard
            continue
        if lower in _COMMANDER_HEADERS:
            current_board = CardBoard.commander
            continue

        # Skip comment lines
        if line.startswith("//") or line.startswith("#"):
            continue

        m = _LINE_RE.match(line)
        if not m:
            continue

        qty_str, card_name = m.group(1), m.group(2).strip()
        quantity = int(qty_str) if qty_str else 1
        card_name = card_name.strip()

        if card_name:
            entries.append((quantity, card_name, current_board))

    return entries


async def import_decklist(
    *,
    session: AsyncSession,
    user_id: uuid.UUID,
    name: str,
    format: str,
    description: str | None,
    decklist: str,
) -> tuple[Deck, int, list[str], list[str]]:
    """
    Parse decklist, resolve cards via Scryfall, persist to DB.

    Returns:
        (deck, resolved_count, unresolved_names, warnings)
    """
    entries = _parse_decklist(decklist)
    if not entries:
        raise ValueError("Deck list is empty or could not be parsed.")

    deck_format = DeckFormat(format)
    deck = Deck(
        user_id=user_id,
        name=name,
        format=deck_format,
        description=description,
    )
    session.add(deck)
    await session.flush()  # get deck.id without committing

    resolved = 0
    unresolved: list[str] = []
    warnings: list[str] = []

    for quantity, card_name, board in entries:
        try:
            card_data = await get_card_by_name(card_name)
            deck_card = DeckCard(
                deck_id=deck.id,
                scryfall_id=card_data.scryfall_id,
                card_name=card_data.name,  # use canonical Scryfall name
                quantity=quantity,
                board=board,
            )
            session.add(deck_card)
            resolved += 1

            # Warn if card is not legal in the specified format
            legality = card_data.legalities.get(format.lower(), "not_legal")
            if legality not in ("legal", "restricted"):
                warnings.append(
                    f"{card_data.name} is {legality} in {format}"
                )
        except CardNotFoundError:
            logger.warning("deck_importer: card not found", card=card_name)
            unresolved.append(card_name)
        except ScryfallError as exc:
            logger.error("deck_importer: scryfall error", card=card_name, error=str(exc))
            unresolved.append(card_name)

    await session.commit()
    await session.refresh(deck)

    logger.info(
        "deck_importer: import complete",
        deck_id=str(deck.id),
        resolved=resolved,
        unresolved=len(unresolved),
        warnings=len(warnings),
    )

    return deck, resolved, unresolved, warnings
