"""
GET /cards/search — lightweight Scryfall search endpoint for the frontend.

Accepts full Scryfall query syntax (same as what the card_search_agent uses).
Results are served from the Postgres cache when fresh (24 hr TTL), otherwise
fetched from Scryfall and cached.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from stack_sage.api.deps import CurrentUser
from stack_sage.exceptions import ScryfallError
from stack_sage.tools.scryfall import search_cards

router = APIRouter(prefix="/cards", tags=["cards"])


class CardSearchItem(BaseModel):
    scryfall_id: str
    name: str
    oracle_text: str | None
    mana_cost: str | None
    cmc: float | None
    type_line: str | None
    colors: list[str]
    legalities: dict[str, str]
    image_uri: str | None


@router.get("/search", response_model=list[CardSearchItem])
async def card_search(
    current_user: CurrentUser,
    q: str = Query(..., min_length=1, description="Scryfall query syntax"),
    format: str | None = Query(None, description="Optional format filter, e.g. 'standard'"),
) -> list[CardSearchItem]:
    try:
        results = await search_cards(q, format_filter=format)
    except ScryfallError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return [
        CardSearchItem(
            scryfall_id=c.scryfall_id,
            name=c.name,
            oracle_text=c.oracle_text,
            mana_cost=c.mana_cost,
            cmc=c.cmc,
            type_line=c.type_line,
            colors=c.colors,
            legalities=c.legalities,
            image_uri=c.image_uri,
        )
        for c in results
    ]
