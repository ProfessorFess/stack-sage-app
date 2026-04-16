"""
Typed AgentOutput subclasses. Each sub-agent appends one of these to
StackSageState.agent_outputs. The response_assembler reads from this list.
"""
from dataclasses import dataclass, field


@dataclass
class AgentOutput:
    agent_name: str
    confidence: float = 1.0
    error: str | None = None


# ── Rules judge ───────────────────────────────────────────────────────────────
@dataclass
class CRCitation:
    rule_number: str
    rule_text: str
    relevance_score: float


@dataclass
class RulesJudgingResult(AgentOutput):
    agent_name: str = "rules_judge"
    ruling_text: str = ""
    cited_rules: list[CRCitation] = field(default_factory=list)
    is_ambiguous: bool = False
    requires_context: list[str] = field(default_factory=list)
    # e.g. ["game_state", "stack_contents"] if the judge needs more info


# ── Card search ───────────────────────────────────────────────────────────────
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


@dataclass
class CardSearchResult(AgentOutput):
    agent_name: str = "card_search"
    cards: list[CardData] = field(default_factory=list)
    query_used: str = ""
    format_filter: str | None = None


# ── Meta analysis ─────────────────────────────────────────────────────────────
@dataclass
class TierEntry:
    deck_name: str
    tier: str
    win_rate: float | None
    play_rate: float | None


@dataclass
class MetaAnalysisResult(AgentOutput):
    agent_name: str = "meta_analysis"
    format: str = ""
    tier_list: list[TierEntry] = field(default_factory=list)
    matchup_notes: str = ""
    source: str = ""
    data_age_hours: float | None = None
    is_live_data: bool = False


# ── Deck builder ──────────────────────────────────────────────────────────────
@dataclass
class CardSuggestion:
    scryfall_id: str
    name: str
    reason: str
    synergy_score: float
    replaces: str | None = None  # card name this suggestion displaces


@dataclass
class DeckSuggestionResult(AgentOutput):
    agent_name: str = "deck_builder"
    suggestions: list[CardSuggestion] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    curve_analysis: dict = field(default_factory=dict)
    # e.g. {"before": {1: 4, 2: 8, ...}, "after": {1: 4, 2: 9, ...}}
    format_violations: list[str] = field(default_factory=list)
    # card names that would be illegal in active_format
    synergy_notice: str | None = None
    # set to SYNERGY_UNAVAILABLE_SENTINEL when card_embeddings lookup failed
