"""Build the LangGraph graph — MemorySaver, and skip RAG on clarification turns."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

from src.agent.nodes import (
    node_clarify,
    node_dsl2sql,
    node_execute,
    node_format_response,
    node_nl2dsl,
    node_rag_recall,
    node_validate_sql,
    route_after_nl2dsl,
    route_after_validate,
    route_entry,
)
from src.models.state import AgentState


def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("rag_recall", node_rag_recall)
    builder.add_node("nl2dsl", node_nl2dsl)
    builder.add_node("clarify", node_clarify)
    builder.add_node("compile", node_dsl2sql)
    builder.add_node("validate", node_validate_sql)
    builder.add_node("execute", node_execute)
    builder.add_node("format", node_format_response)

    builder.set_conditional_entry_point(
        route_entry,
        {
            "rag_recall": "rag_recall",
            "nl2dsl": "nl2dsl",
        },
    )

    builder.add_edge("rag_recall", "nl2dsl")
    builder.add_conditional_edges(
        "nl2dsl",
        route_after_nl2dsl,
        {"clarify": "clarify", "compile": "compile"},
    )
    builder.add_edge("clarify", END)
    builder.add_edge("compile", "validate")
    builder.add_conditional_edges(
        "validate",
        route_after_validate,
        {"execute": "execute", "error": END},
    )
    builder.add_edge("execute", "format")
    builder.add_edge("format", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)
