"""
Graph builder — compiles the StackSage StateGraph.

Linear 4-node topology:
  profile_loader → stack_sage_agent → response_formatter → profile_writer → END

The agent node handles reasoning and tool calls. The formatter reshapes the
agent's freeform reply into {answer, citations, reasoning} for the UI.
Call build_graph() once at app startup (after checkpointer is ready).
"""
from langgraph.graph import END, StateGraph

from stack_sage.agents.nodes.agent import stack_sage_agent
from stack_sage.agents.nodes.formatter import response_formatter
from stack_sage.agents.nodes.profile_loader import profile_loader
from stack_sage.agents.nodes.profile_writer import profile_writer
from stack_sage.graph.state import StackSageState


async def build_graph(checkpointer):
    """Compile and return the StackSage graph with AsyncPostgresSaver checkpointing."""
    graph = StateGraph(StackSageState)

    graph.add_node("profile_loader", profile_loader)
    graph.add_node("stack_sage_agent", stack_sage_agent)
    graph.add_node("response_formatter", response_formatter)
    graph.add_node("profile_writer", profile_writer)

    graph.set_entry_point("profile_loader")
    graph.add_edge("profile_loader", "stack_sage_agent")
    graph.add_edge("stack_sage_agent", "response_formatter")
    graph.add_edge("response_formatter", "profile_writer")
    graph.add_edge("profile_writer", END)

    return graph.compile(checkpointer=checkpointer)
