"""LangGraph Agent 节点实现"""

from pathlib import Path

import yaml

from src.agent.deps import get_compiler, get_executor, get_generator, get_retriever, get_store, get_validator
from src.models.dsl import QueryDSL
from src.models.state import AgentState


def route_entry(state: AgentState) -> str:
    """
    澄清续接：上轮 needs_clarification=True 且存在 clarification_context
    → 跳过 RAG，直接进入 nl2dsl，复用 state["rag_context"]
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
                "模型服务暂时过载（错误码 529），请稍后再试。"
                "这与问法无关，无需修改查询语句。"
            )
        elif "401" in err or "403" in err or "API key" in err.lower():
            question = "模型鉴权失败，请检查 .env 中的 API Key 配置。"
        else:
            question = (
                f"查询理解失败：{err}。"
                "可稍后重试，或换一种问法，例如：查2024年10月每天的GMV"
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
        question = f"检测到多个匹配指标：{'、'.join(names)}。请问您指的是哪一个？"
    else:
        question = dsl.get("clarification_question", "请补充更多信息。")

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
            "response": f"SQL 校验失败: {err}",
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
