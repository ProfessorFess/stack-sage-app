"""
Graph builder — compiles the full StackSage StateGraph.

Call build_graph() once at app startup (after checkpointer is ready).
The compiled graph is then stored on app.state for use by the chat router.
"""
from langgraph.graph import END, StateGraph

from stack_sage.agents.nodes.clarification_gate import clarification_gate
from stack_sage.agents.nodes.deck_builder import deck_builder_agent
from stack_sage.agents.nodes.meta_analysis import meta_analysis_agent
from stack_sage.agents.nodes.profile_loader import profile_loader
from stack_sage.agents.nodes.profile_writer import profile_writer
from stack_sage.agents.nodes.response_assembler import response_assembler
from stack_sage.agents.nodes.rules_judge import rules_judge_agent
from stack_sage.agents.nodes.supervisor import supervisor_agent
from stack_sage.graph.checkpointer import get_checkpointer
from stack_sage.graph.edges import (
    AGENT_NODE_MAP,
    after_clarification_gate,
    after_supervisor,
)
from stack_sage.graph.state import StackSageState

# card_search is imported here; the real node is in Phase 6
# For now we use the stub from agents/nodes/card_search.py
from stack_sage.agents.nodes.card_search import card_search_agent  # noqa: E402


async def build_graph():
    """Compile and return the StackSage graph with AsyncPostgresSaver checkpointing."""
    checkpointer = await get_checkpointer()

    graph = StateGraph(StackSageState)

    # ── Register all nodes ────────────────────────────────────────────────────
    graph.add_node("profile_loader", profile_loader)
    graph.add_node("clarification_gate", clarification_gate)
    graph.add_node("supervisor_agent", supervisor_agent)
    graph.add_node("card_search_agent", card_search_agent)
    graph.add_node("rules_judge_agent", rules_judge_agent)
    graph.add_node("meta_analysis_agent", meta_analysis_agent)
    graph.add_node("deck_builder_agent", deck_builder_agent)
    graph.add_node("response_assembler", response_assembler)
    graph.add_node("profile_writer", profile_writer)

    # ── Entry point ───────────────────────────────────────────────────────────
    graph.set_entry_point("profile_loader")

    # ── Fixed edges ───────────────────────────────────────────────────────────
    graph.add_edge("profile_loader", "clarification_gate")
    graph.add_edge("response_assembler", "profile_writer")
    graph.add_edge("profile_writer", END)

    # ── Conditional edges ─────────────────────────────────────────────────────
    graph.add_conditional_edges(
        "clarification_gate",
        after_clarification_gate,
        {
            "__end__": END,
            "supervisor_agent": "supervisor_agent",
        },
    )

    # Sequential fan-out: supervisor → agents → assembler
    # Each agent routes back through this same conditional edge
    all_agent_nodes = list(AGENT_NODE_MAP.values())
    routing_map = {node: node for node in all_agent_nodes}
    routing_map["response_assembler"] = "response_assembler"

    graph.add_conditional_edges(
        "supervisor_agent",
        after_supervisor,
        routing_map,
    )

    for agent_node in all_agent_nodes:
        graph.add_conditional_edges(
            agent_node,
            after_supervisor,
            routing_map,
        )

    return graph.compile(checkpointer=checkpointer)
