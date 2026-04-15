"""Unit tests for supervisor routing logic."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.messages import HumanMessage

from stack_sage.agents.nodes.supervisor import supervisor_agent
from stack_sage.graph.state import StackSageState


def _make_state(message: str) -> StackSageState:
    return {
        "messages": [HumanMessage(content=message)],
        "user_id": "00000000-0000-0000-0000-000000000001",
        "thread_id": "thread-1",
        "user_profile": None,
        "active_format": "modern",
        "active_deck": None,
        "route_targets": [],
        "agent_outputs": [],
        "clarification_q": None,
        "is_clarifying": False,
    }


@pytest.mark.asyncio
async def test_supervisor_card_search_routing():
    mock_response = MagicMock()
    mock_response.content = '["card_search"]'

    with patch("stack_sage.agents.nodes.supervisor.ChatOpenAI") as MockLLM:
        instance = MockLLM.return_value
        instance.ainvoke = AsyncMock(return_value=mock_response)

        result = await supervisor_agent(_make_state("What does Lightning Bolt do?"))

    assert result["route_targets"] == ["card_search"]


@pytest.mark.asyncio
async def test_supervisor_rules_routing():
    mock_response = MagicMock()
    mock_response.content = '["rules_judge"]'

    with patch("stack_sage.agents.nodes.supervisor.ChatOpenAI") as MockLLM:
        instance = MockLLM.return_value
        instance.ainvoke = AsyncMock(return_value=mock_response)

        result = await supervisor_agent(_make_state("Does Counterspell work on split second?"))

    assert result["route_targets"] == ["rules_judge"]


@pytest.mark.asyncio
async def test_supervisor_invalid_json_falls_back():
    mock_response = MagicMock()
    mock_response.content = "I cannot determine the routing."

    with patch("stack_sage.agents.nodes.supervisor.ChatOpenAI") as MockLLM:
        instance = MockLLM.return_value
        instance.ainvoke = AsyncMock(return_value=mock_response)

        result = await supervisor_agent(_make_state("???"))

    assert result["route_targets"] == ["card_search"]


@pytest.mark.asyncio
async def test_supervisor_multi_target():
    mock_response = MagicMock()
    mock_response.content = '["card_search", "deck_builder"]'

    with patch("stack_sage.agents.nodes.supervisor.ChatOpenAI") as MockLLM:
        instance = MockLLM.return_value
        instance.ainvoke = AsyncMock(return_value=mock_response)

        result = await supervisor_agent(
            _make_state("Should I add Counterspell to my Modern control deck?")
        )

    assert set(result["route_targets"]) == {"card_search", "deck_builder"}
