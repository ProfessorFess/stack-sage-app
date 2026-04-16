"""
Deck CRUD + plain-text import endpoints.

All routes are scoped to the authenticated user — users can only access
their own decks (application-level user_id scoping).
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from stack_sage.api.deps import CurrentUser, DB
from stack_sage.api.schemas.deck import (
    DeckCardAdd,
    DeckCardUpdate,
    DeckCreate,
    DeckDetailResponse,
    DeckImportRequest,
    DeckImportResponse,
    DeckResponse,
    DeckUpdate,
    DeckCardResponse,
)
from stack_sage.db.models.card import Card
from stack_sage.db.models.deck import CardBoard, Deck, DeckCard, DeckFormat
from stack_sage.services.deck_importer import import_decklist

router = APIRouter(prefix="/decks", tags=["decks"])


def _deck_to_response(deck: Deck) -> DeckResponse:
    card_count = sum(c.quantity for c in deck.cards) if deck.cards else 0
    return DeckResponse(
        id=deck.id,
        name=deck.name,
        format=deck.format.value,
        description=deck.description,
        card_count=card_count,
    )


async def _deck_to_detail(deck: Deck, db) -> DeckDetailResponse:
    """Build DeckDetailResponse, enriching each card with cached Scryfall data."""
    scryfall_ids = [c.scryfall_id for c in (deck.cards or [])]
    card_cache: dict[str, Card] = {}
    if scryfall_ids:
        cache_result = await db.execute(
            select(Card).where(Card.scryfall_id.in_(scryfall_ids))
        )
        for cached_card in cache_result.scalars().all():
            card_cache[cached_card.scryfall_id] = cached_card

    card_count = sum(c.quantity for c in deck.cards) if deck.cards else 0
    cards = []
    for c in (deck.cards or []):
        cached = card_cache.get(c.scryfall_id)
        cards.append(DeckCardResponse(
            id=c.id,
            scryfall_id=c.scryfall_id,
            card_name=c.card_name,
            quantity=c.quantity,
            board=c.board.value,
            cmc=cached.cmc if cached else None,
            mana_cost=cached.mana_cost if cached else None,
            type_line=cached.type_line if cached else None,
            image_uri=cached.image_uri if cached else None,
            colors=cached.colors if cached else [],
        ))
    return DeckDetailResponse(
        id=deck.id,
        name=deck.name,
        format=deck.format.value,
        description=deck.description,
        card_count=card_count,
        cards=cards,
    )


# ── List decks ────────────────────────────────────────────────────────────────

@router.get("", response_model=list[DeckResponse])
async def list_decks(current_user: CurrentUser, db: DB) -> list[DeckResponse]:
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.user_id == current_user.id)
        .order_by(Deck.created_at.desc())
    )
    decks = result.scalars().all()
    return [_deck_to_response(d) for d in decks]


# ── Create deck ───────────────────────────────────────────────────────────────

@router.post("", response_model=DeckDetailResponse, status_code=201)
async def create_deck(
    body: DeckCreate, current_user: CurrentUser, db: DB
) -> DeckDetailResponse:
    deck = Deck(
        user_id=current_user.id,
        name=body.name,
        format=DeckFormat(body.format),
        description=body.description,
    )
    db.add(deck)
    await db.commit()
    await db.refresh(deck)
    # Eager-load cards (empty for a new deck)
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck.id)
    )
    deck = result.scalar_one()
    return await _deck_to_detail(deck, db)


# ── Get deck ──────────────────────────────────────────────────────────────────

@router.get("/{deck_id}", response_model=DeckDetailResponse)
async def get_deck(
    deck_id: uuid.UUID, current_user: CurrentUser, db: DB
) -> DeckDetailResponse:
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck_id, Deck.user_id == current_user.id)
    )
    deck = result.scalar_one_or_none()
    if deck is None:
        raise HTTPException(status_code=404, detail="Deck not found")
    return await _deck_to_detail(deck, db)


# ── Update deck ───────────────────────────────────────────────────────────────

@router.patch("/{deck_id}", response_model=DeckDetailResponse)
async def update_deck(
    deck_id: uuid.UUID, body: DeckUpdate, current_user: CurrentUser, db: DB
) -> DeckDetailResponse:
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck_id, Deck.user_id == current_user.id)
    )
    deck = result.scalar_one_or_none()
    if deck is None:
        raise HTTPException(status_code=404, detail="Deck not found")

    if body.name is not None:
        deck.name = body.name
    if body.format is not None:
        deck.format = DeckFormat(body.format)
    if body.description is not None:
        deck.description = body.description

    await db.commit()
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck.id)
    )
    deck = result.scalar_one()
    return await _deck_to_detail(deck, db)


# ── Delete deck ───────────────────────────────────────────────────────────────

@router.delete("/{deck_id}")
async def delete_deck(
    deck_id: uuid.UUID, current_user: CurrentUser, db: DB
) -> Response:
    result = await db.execute(
        select(Deck).where(Deck.id == deck_id, Deck.user_id == current_user.id)
    )
    deck = result.scalar_one_or_none()
    if deck is None:
        raise HTTPException(status_code=404, detail="Deck not found")

    await db.delete(deck)
    await db.commit()
    return Response(status_code=204)


# ── Import deck ───────────────────────────────────────────────────────────────

@router.post("/import", response_model=DeckImportResponse, status_code=201)
async def import_deck(
    body: DeckImportRequest, current_user: CurrentUser, db: DB
) -> DeckImportResponse:
    """
    Import a plain-text deck list.

    Format: one card per line — `4 Lightning Bolt` or `1x Black Lotus`.
    A blank line (or `Sideboard:` header) separates main deck from sideboard.
    Unrecognized card names are skipped and returned in `unresolved`.
    """
    try:
        deck, resolved, unresolved, warnings = await import_decklist(
            session=db,
            user_id=current_user.id,
            name=body.name,
            format=body.format,
            description=body.description,
            decklist=body.decklist,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Reload with cards eagerly loaded (import_decklist already committed)
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck.id)
    )
    deck = result.scalar_one()

    return DeckImportResponse(
        deck=await _deck_to_detail(deck, db),
        resolved=resolved,
        unresolved=unresolved,
        warnings=warnings,
    )

# ── Format validation constants ───────────────────────────────────────────────

# Max sideboard size per format (None = no cap, 0 = no sideboard allowed)
_SIDEBOARD_CAPS: dict[str, int | None] = {
    "standard":  15,
    "pioneer":   15,
    "modern":    15,
    "legacy":    15,
    "vintage":   15,
    "pauper":    15,
    "commander": 0,
    "draft":     None,
    "sealed":    None,
}

# Max copies of any single non-basic card per board (1 = singleton)
_COPY_LIMITS: dict[str, int] = {
    "commander": 1,
}
_DEFAULT_COPY_LIMIT = 4

_BASIC_LAND_NAMES: frozenset[str] = frozenset({
    "plains", "island", "swamp", "mountain", "forest", "wastes",
    "snow-covered plains", "snow-covered island", "snow-covered swamp",
    "snow-covered mountain", "snow-covered forest",
})


async def _is_basic_land(scryfall_id: str, card_name: str, db) -> bool:
    if card_name.lower() in _BASIC_LAND_NAMES:
        return True
    result = await db.execute(
        select(Card.type_line).where(Card.scryfall_id == scryfall_id)
    )
    type_line = result.scalar_one_or_none()
    return bool(type_line and "Basic" in type_line and "Land" in type_line)


async def _get_deck_or_404(deck_id: uuid.UUID, user_id, db) -> Deck:
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck_id, Deck.user_id == user_id)
    )
    deck = result.scalar_one_or_none()
    if deck is None:
        raise HTTPException(status_code=404, detail="Deck not found")
    return deck


async def _validate_card_addition(
    deck: Deck,
    card_name: str,
    scryfall_id: str,
    board: str,
    quantity: int,
    db,
    exclude_card_id: uuid.UUID | None = None,
) -> None:
    """Raise 422 if the addition would violate format rules."""
    fmt = deck.format.value
    is_basic = await _is_basic_land(scryfall_id, card_name, db)

    # ── Sideboard cap ─────────────────────────────────────────────────────────
    if board == "sideboard":
        cap = _SIDEBOARD_CAPS.get(fmt)
        if cap == 0:
            raise HTTPException(
                status_code=422,
                detail=f"{fmt.capitalize()} does not allow a sideboard.",
            )
        if cap is not None:
            current = sum(
                c.quantity for c in deck.cards
                if c.board.value == "sideboard"
                and (exclude_card_id is None or c.id != exclude_card_id)
            )
            if current + quantity > cap:
                remaining = cap - current
                raise HTTPException(
                    status_code=422,
                    detail=f"Sideboard is at capacity ({cap} cards max for {fmt}). "
                           f"{remaining} slot(s) remaining.",
                )

    # ── Copy limit (non-basic cards only) ─────────────────────────────────────
    if not is_basic:
        limit = _COPY_LIMITS.get(fmt, _DEFAULT_COPY_LIMIT)

        if fmt == "commander":
            # Singleton rule spans the entire deck
            existing = sum(
                c.quantity for c in deck.cards
                if c.card_name.lower() == card_name.lower()
                and (exclude_card_id is None or c.id != exclude_card_id)
            )
        else:
            # 4-copy rule is per-board
            existing = sum(
                c.quantity for c in deck.cards
                if c.card_name.lower() == card_name.lower()
                and c.board.value == board
                and (exclude_card_id is None or c.id != exclude_card_id)
            )

        if existing + quantity > limit:
            word = "copy" if limit == 1 else "copies"
            raise HTTPException(
                status_code=422,
                detail=f"Cannot have more than {limit} {word} of \"{card_name}\" "
                       f"in {fmt}.",
            )


async def _reload_deck(deck_id: uuid.UUID, db) -> Deck:
    result = await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck_id)
    )
    return result.scalar_one()


# ── Add card to deck ──────────────────────────────────────────────────────────

@router.post("/{deck_id}/cards", response_model=DeckDetailResponse)
async def add_card_to_deck(
    deck_id: uuid.UUID,
    body: DeckCardAdd,
    current_user: CurrentUser,
    db: DB,
) -> DeckDetailResponse:
    deck = await _get_deck_or_404(deck_id, current_user.id, db)
    await _validate_card_addition(
        deck, body.card_name, body.scryfall_id, body.board, body.quantity, db
    )

    # Increment quantity if this printing + board already exists, else insert
    existing = next(
        (c for c in deck.cards
         if c.scryfall_id == body.scryfall_id and c.board.value == body.board),
        None,
    )
    if existing:
        existing.quantity += body.quantity
    else:
        db.add(DeckCard(
            deck_id=deck.id,
            scryfall_id=body.scryfall_id,
            card_name=body.card_name,
            quantity=body.quantity,
            board=CardBoard(body.board),
        ))

    await db.commit()
    deck = await _reload_deck(deck_id, db)
    return await _deck_to_detail(deck, db)


# ── Update card quantity ──────────────────────────────────────────────────────

@router.patch("/{deck_id}/cards/{card_id}", response_model=DeckDetailResponse)
async def update_deck_card(
    deck_id: uuid.UUID,
    card_id: uuid.UUID,
    body: DeckCardUpdate,
    current_user: CurrentUser,
    db: DB,
) -> DeckDetailResponse:
    deck = await _get_deck_or_404(deck_id, current_user.id, db)

    card = next((c for c in deck.cards if c.id == card_id), None)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found in deck")

    delta = body.quantity - card.quantity
    if delta > 0:
        # Only validate increases — decreases are always valid
        await _validate_card_addition(
            deck,
            card.card_name,
            card.scryfall_id,
            card.board.value,
            delta,
            db,
            exclude_card_id=card.id,
        )

    card.quantity = body.quantity
    await db.commit()
    deck = await _reload_deck(deck_id, db)
    return await _deck_to_detail(deck, db)


# ── Remove card from deck ─────────────────────────────────────────────────────

@router.delete("/{deck_id}/cards/{card_id}", response_model=DeckDetailResponse)
async def remove_card_from_deck(
    deck_id: uuid.UUID,
    card_id: uuid.UUID,
    current_user: CurrentUser,
    db: DB,
) -> DeckDetailResponse:
    deck = await _get_deck_or_404(deck_id, current_user.id, db)

    card = next((c for c in deck.cards if c.id == card_id), None)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found in deck")

    await db.delete(card)
    await db.commit()
    deck = await _reload_deck(deck_id, db)
    return await _deck_to_detail(deck, db)
