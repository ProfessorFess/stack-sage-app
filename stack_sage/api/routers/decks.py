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
    DeckCreate,
    DeckDetailResponse,
    DeckImportRequest,
    DeckImportResponse,
    DeckResponse,
    DeckUpdate,
    DeckCardResponse,
)
from stack_sage.db.models.deck import Deck, DeckCard, DeckFormat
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


def _deck_to_detail(deck: Deck) -> DeckDetailResponse:
    card_count = sum(c.quantity for c in deck.cards) if deck.cards else 0
    cards = [
        DeckCardResponse(
            id=c.id,
            scryfall_id=c.scryfall_id,
            card_name=c.card_name,
            quantity=c.quantity,
            board=c.board.value,
        )
        for c in (deck.cards or [])
    ]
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
    await db.execute(
        select(Deck)
        .options(selectinload(Deck.cards))
        .where(Deck.id == deck.id)
    )
    return _deck_to_detail(deck)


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
    return _deck_to_detail(deck)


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
    await db.refresh(deck)
    return _deck_to_detail(deck)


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
        deck=_deck_to_detail(deck),
        resolved=resolved,
        unresolved=unresolved,
        warnings=warnings,
    )
