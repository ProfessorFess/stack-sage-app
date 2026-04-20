"""
Shared data types used by tools and services.

CardData and CardSuggestion are kept here because scryfall.py and
synergy_scorer.py both reference them and are otherwise unchanged.
"""
from dataclasses import dataclass


@dataclass
class CRCitation:
    rule_number: str
    rule_text: str
    relevance_score: float


@dataclass
class CardData:
    scryfall_id: str
    name: str
    oracle_text: str | None
    mana_cost: str | None
    cmc: float | None
    type_line: str | None
    colors: list[str]
    legalities: dict[str, str]
    image_uri: str | None
    prices_usd: str | None = None
    prices_usd_foil: str | None = None


@dataclass
class CardSuggestion:
    scryfall_id: str
    name: str
    reason: str
    synergy_score: float
    replaces: str | None = None  # card name this suggestion displaces
