"""LangGraph AgentState definition."""

from typing import Annotated, Optional, TypedDict

from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    user_input: str
    rag_context: list
    dsl: Optional[dict]
    sql: Optional[str]
    query_result: Optional[list[dict]]
    response: str
    needs_clarification: bool
    clarification_context: Optional[dict]
    sql_error: Optional[str]
