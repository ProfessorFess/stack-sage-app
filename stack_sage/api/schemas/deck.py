from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, Field


# ── Card schemas ──────────────────────────────────────────────────────────────

class DeckCardResponse(BaseModel):
    id: uuid.UUID
    scryfall_id: str
    card_name: str
    quantity: int
    board: Literal["main", "sideboard", "commander"]
    # Enriched from the local card cache — may be None if not yet cached
    cmc: float | None = None
    mana_cost: str | None = None
    type_line: str | None = None
    image_uri: str | None = None
    colors: list[str] = []

    model_config = {"from_attributes": True}


# ── Deck schemas ──────────────────────────────────────────────────────────────

class DeckCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    format: Literal["standard", "pioneer", "modern", "legacy", "vintage", "commander", "pauper"]
    description: str | None = Field(None, max_length=1000)


class DeckUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    format: Literal["standard", "pioneer", "modern", "legacy", "vintage", "commander", "pauper"] | None = None
    description: str | None = Field(None, max_length=1000)


class DeckResponse(BaseModel):
    id: uuid.UUID
    name: str
    format: str
    description: str | None
    card_count: int

    model_config = {"from_attributes": True}


class DeckDetailResponse(DeckResponse):
    cards: list[DeckCardResponse] = []


# ── Card mutation schemas ─────────────────────────────────────────────────────

class DeckCardAdd(BaseModel):
    scryfall_id: str
    card_name: str
    board: Literal["main", "sideboard", "commander"]
    quantity: int = Field(1, ge=1, le=99)


class DeckCardUpdate(BaseModel):
    quantity: int = Field(..., ge=1, le=99)


# ── Import schemas ────────────────────────────────────────────────────────────

class DeckImportRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    format: Literal["standard", "pioneer", "modern", "legacy", "vintage", "commander", "pauper"]
    description: str | None = Field(None, max_length=1000)
    decklist: str = Field(
        ...,
        description=(
            "Plain-text deck list. Each line: [quantity] [card name]. "
            "Sideboard section started by a blank line or 'Sideboard:' header."
        ),
        min_length=1,
    )


class DeckImportResponse(BaseModel):
    deck: DeckDetailResponse
    resolved: int
    unresolved: list[str]
    warnings: list[str]
