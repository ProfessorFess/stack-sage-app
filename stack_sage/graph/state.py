"""
Shared LangGraph state. Every node receives the full state and returns
a partial update dict. LangGraph merges updates via the Annotated reducers.
"""
import uuid
from typing import Annotated, Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from stack_sage.graph.outputs import AgentOutput  # noqa: F401 (re-exported for node convenience)


class UserProfile(TypedDict):
    user_id: str
    email: str
    skill_level: str          # "new" | "casual" | "competitive"
    preferred_formats: list[str]
    building_style: dict[str, Any]


class DeckEntry(TypedDict):
    deck_id: str
    name: str
    format: str
    cards: list[dict]         # {scryfall_id, card_name, quantity, board}


class StackSageState(TypedDict):
    # Full conversation history — LangGraph manages append via add_messages
    messages: Annotated[list[AnyMessage], add_messages]

    # Identity — set by the API layer before graph invocation
    user_id: str
    thread_id: str

    # Hydrated by profile_loader, updated by profile_writer
    user_profile: UserProfile | None
    active_format: str | None
    active_deck: DeckEntry | None

    # All user decks (name + id + format), set by profile_loader.
    # Lets deck_builder resolve named decks without an extra DB round-trip.
    available_decks: list[dict]

    # Routing — set by supervisor, consumed by graph edges
    route_targets: list[str]

    # Per-agent focused sub-queries, set by supervisor.
    # Keys match route_target names: "rules_judge", "meta_analysis", etc.
    # Each agent reads its own key and falls back to last_human if absent.
    sub_queries: dict[str, str]

    # Deck name extracted from the user's message by the supervisor.
    # deck_builder uses this to resolve a named deck from available_decks.
    mentioned_deck: str | None

    # Sub-agent results — reset by profile_loader each turn, agents append manually
    agent_outputs: list[AgentOutput]

    # Clarification gate
    clarification_q: str | None
    is_clarifying: bool
    # Incremented each time clarification_gate fires. Circuit-breaks at > 1
    # to prevent the graph from suspending indefinitely on ambiguous input.
    clarification_count: int
