"""
Shared LangGraph state. Every node receives the full state and returns
a partial update dict. LangGraph merges updates via the Annotated reducers.
"""
import uuid
from typing import Annotated, Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict

from stack_sage.graph.outputs import AgentOutput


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


def _merge_agent_outputs(
    existing: list[AgentOutput], new: list[AgentOutput]
) -> list[AgentOutput]:
    """Reducer: append new outputs, preserving prior turn results."""
    return existing + new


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

    # Routing — set by supervisor, consumed by graph edges
    route_targets: list[str]

    # Sub-agent results — appended each turn, read by response_assembler
    agent_outputs: Annotated[list[AgentOutput], _merge_agent_outputs]

    # Clarification gate
    clarification_q: str | None
    is_clarifying: bool
