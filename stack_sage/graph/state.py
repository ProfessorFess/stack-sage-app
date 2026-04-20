"""
Shared LangGraph state. Every node receives the full state and returns
a partial update dict. LangGraph merges updates via the Annotated reducers.
"""
from typing import Annotated, Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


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
    available_decks: list[dict]

    # Set by response_formatter: {"answer": str, "citations": list[str], "reasoning": str}
    formatted_response: dict | None
