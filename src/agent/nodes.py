"""LangGraph agent node implementations."""

from src.agent.deps import get_compiler, get_executor, get_generator, get_retriever, get_store, get_validator
from src.models.dsl import QueryDSL
from src.models.state import AgentState


def route_entry(state: AgentState) -> str:
    """
    Clarification follow-up: the previous turn set needs_clarification=True and stored clarification_context.
    Skip RAG and go straight to nl2dsl, reusing state["rag_context"].
    """
    if state.get("clarification_context") and state.get("needs_clarification") is True:
        return "nl2dsl"
    return "rag_recall"


def route_after_nl2dsl(state: AgentState) -> str:
    if state.get("needs_clarification"):
        return "clarify"
    return "compile"


def route_after_validate(state: AgentState) -> str:
    if state.get("sql_error"):
        return "error"
    return "execute"


def node_rag_recall(state: AgentState) -> AgentState:
    if state.get("rag_context") and state.get("clarification_context"):
        return state

    retriever = get_retriever()
    docs = retriever.recall(state["user_input"])
    return {**state, "rag_context": docs}


def node_nl2dsl(state: AgentState) -> AgentState:
    clarification_answer = None
    if state.get("clarification_context"):
        clarification_answer = state["user_input"]

    generator = get_generator()
    validator = get_validator()
    store = get_store()

    try:
        raw_json = generator.generate(
            user_input=state["user_input"],
            rag_context=state.get("rag_context", []),
            metric_whitelist=store.get_whitelist_prompt(),
            clarification_answer=clarification_answer,
        )
        dsl = QueryDSL.model_validate_json(raw_json)
        dsl = validator.validate(dsl, store, user_input=state["user_input"])
    except Exception as e:
        err = str(e)
        if "529" in err or "Overloaded" in err or "temporarily overloaded" in err.lower():
            question = (
                "The model service is temporarily overloaded (error 529). Please try again later. "
                "This is not caused by the wording, so you do not need to change the question."
            )
        elif "401" in err or "403" in err or "API key" in err.lower():
            question = "Model authentication failed. Check the API key in .env."
        else:
            question = (
                f"Could not understand the query: {err}. "
                "Try again later, or rephrase it, for example: daily GMV for October 2024"
            )
        dsl = QueryDSL(
            metric_id="gmv_total",
            needs_clarification=True,
            clarification_question=question,
        )

    updates: dict = {
        "dsl": dsl.model_dump(),
        "needs_clarification": dsl.needs_clarification,
    }
    if not dsl.needs_clarification:
        updates["clarification_context"] = None

    return {**state, **updates}


def node_clarify(state: AgentState) -> AgentState:
    store = get_store()
    dsl = state["dsl"]
    candidates = dsl.get("ambiguous_metrics", [])
    if candidates:
        names = [store.get_metric(m).name for m in candidates if store.get_metric(m)]
        question = (
            f"More than one metric matches: {', '.join(names)}. Which one do you mean?"
        )
    else:
        question = dsl.get("clarification_question", "Please add more detail.")

    return {
        **state,
        "response": question,
        "clarification_context": {
            "candidates": candidates,
            "partial_dsl": dsl,
        },
    }


def node_dsl2sql(state: AgentState) -> AgentState:
    compiler = get_compiler()
    dsl = QueryDSL.model_validate(state["dsl"])
    sql = compiler.compile(dsl)
    return {**state, "sql": sql}


def node_validate_sql(state: AgentState) -> AgentState:
    executor = get_executor()
    from src.executor.validator import SQLValidator

    validator = SQLValidator()
    ok, err = validator.validate(state["sql"], executor.conn)
    if not ok:
        return {
            **state,
            "sql_error": err,
            "response": f"SQL validation failed: {err}",
        }
    return {**state, "sql_error": None}


def node_execute(state: AgentState) -> AgentState:
    executor = get_executor()
    result = executor.execute(state["sql"])
    return {**state, "query_result": result}


def node_format_response(state: AgentState) -> AgentState:
    executor = get_executor()
    dsl = QueryDSL.model_validate(state["dsl"])
    response = executor.format_response(state["query_result"], dsl)
    return {**state, "response": response}
