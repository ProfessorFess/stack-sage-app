"""
Conditional edge functions for the StackSage graph.
"""
from stack_sage.graph.state import StackSageState

# Maps route_target strings to node names in the graph
AGENT_NODE_MAP = {
    "card_search": "card_search_agent",
    "rules_judge": "rules_judge_agent",
    "meta_analysis": "meta_analysis_agent",
    "deck_builder": "deck_builder_agent",
}


def after_clarification_gate(state: StackSageState) -> str:
    """Route to END (return clarification question) or continue to supervisor."""
    if state.get("is_clarifying"):
        return "__end__"
    return "supervisor_agent"


def after_supervisor(state: StackSageState) -> str:
    """
    Sequential fan-out: return the first unconsumed route target.
    The graph loops back here after each agent completes.
    We track progress by comparing agent_outputs count to route_targets count.
    """
    targets = state.get("route_targets", [])
    completed = {o.agent_name for o in state.get("agent_outputs", []) if not o.error or o.error != "stub"}

    for target in targets:
        node = AGENT_NODE_MAP.get(target)
        if node and target not in completed:
            return node

    # All targets processed — move to assembler
    return "response_assembler"
