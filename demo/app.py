"""Streamlit Demo — 多轮澄清 + 会话历史（结束归档 / 只读回溯）"""

from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

from src.agent.graph import build_graph

HISTORY_DIR = PROJECT_ROOT / "data" / "chat_history"
HISTORY_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="DataAgent Demo", page_icon="📊", layout="wide")
st.title("📊 DataAgent — 智能数据取数")

# ---------- session_state 初始化 ----------
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []
if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "view_mode" not in st.session_state:
    # "live" = 当前可对话会话；"history" = 只读历史回溯
    st.session_state.view_mode = "live"
if "viewing_history" not in st.session_state:
    st.session_state.viewing_history = None  # 正在查看的历史记录 dict


def _json_safe(obj):
    """把 Timestamp 等不可序列化对象转成字符串，便于落盘。"""
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return obj


def list_history_files() -> list[Path]:
    return sorted(HISTORY_DIR.glob("*.json"), reverse=True)


def load_history(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_current_session() -> Path | None:
    """把当前 messages 归档为一条历史记录，返回文件路径；无消息则返回 None。"""
    if not st.session_state.messages:
        return None

    now = datetime.now()
    session_id = st.session_state.thread_id
    first_user = next(
        (m["content"] for m in st.session_state.messages if m.get("role") == "user"),
        "空会话",
    )
    title = first_user[:40] + ("…" if len(first_user) > 40 else "")

    record = {
        "session_id": session_id,
        "ended_at": now.isoformat(timespec="seconds"),
        "title": title,
        "message_count": len(st.session_state.messages),
        "messages": _json_safe(st.session_state.messages),
    }

    filename = f"{now.strftime('%Y%m%d_%H%M%S')}_{session_id[:8]}.json"
    path = HISTORY_DIR / filename
    with open(path, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)
    return path


def end_current_session() -> None:
    """结束当前会话：归档 → 清空 messages → 换新 thread_id → 回到 live。"""
    saved = save_current_session()
    st.session_state.messages = []
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.view_mode = "live"
    st.session_state.viewing_history = None
    if saved:
        st.toast(f"会话已归档：{saved.name}")
    else:
        st.toast("当前无消息，已直接开启新会话")


def render_messages(messages: list[dict]) -> None:
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg.get("content", ""))
            if msg.get("sql"):
                with st.expander("查看 SQL"):
                    st.code(msg["sql"], language="sql")
            if msg.get("data"):
                st.dataframe(msg["data"])


# ---------- 侧边栏 ----------
with st.sidebar:
    st.subheader("当前会话")
    st.caption(f"Session: `{st.session_state.thread_id[:8]}…`")
    st.caption(
        "模式: "
        + ("🔴 只读历史" if st.session_state.view_mode == "history" else "🟢 进行中")
    )

    if st.button("⏹ 结束当前会话", use_container_width=True, type="primary"):
        end_current_session()
        st.rerun()

    if st.button("🔄 新对话（不归档）", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.session_state.view_mode = "live"
        st.session_state.viewing_history = None
        st.rerun()

    if st.session_state.view_mode == "history":
        if st.button("← 返回当前会话", use_container_width=True):
            st.session_state.view_mode = "live"
            st.session_state.viewing_history = None
            st.rerun()

    st.markdown("---")
    st.subheader("历史记录")
    history_files = list_history_files()
    if not history_files:
        st.caption("暂无已结束的会话")
    else:
        for path in history_files:
            try:
                meta = load_history(path)
            except Exception:
                continue
            label = f"{meta.get('ended_at', path.stem)} · {meta.get('title', path.name)}"
            if st.button(label, key=f"hist_{path.name}", use_container_width=True):
                # 只读查看：不写入 messages，不换 thread_id，不进入模型上下文
                st.session_state.view_mode = "history"
                st.session_state.viewing_history = meta
                st.rerun()

    st.markdown("---")
    st.markdown("**示例查询：**")
    st.markdown("- 查2024年10月每天的GMV")
    st.markdown("- 浙江省新客数按类目")
    st.markdown("- 查GMV ← 触发澄清")
    st.caption("数据时间范围：2024-01-01 ~ 2025-06-30")


# ---------- 主区域：只读历史 / 当前会话 ----------
if st.session_state.view_mode == "history" and st.session_state.viewing_history:
    hist = st.session_state.viewing_history
    st.info(
        f"只读历史 · {hist.get('ended_at', '')} · {hist.get('title', '')}  \n"
        "此内容不会进入模型上下文，也无法继续提问。"
    )
    render_messages(hist.get("messages", []))
else:
    render_messages(st.session_state.messages)

    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    if user_input := st.chat_input("请输入数据查询，如：查2024年10月每天的GMV"):
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("分析中..."):
                try:
                    result = st.session_state.graph.invoke(
                        {
                            "user_input": user_input,
                            "messages": [("user", user_input)],
                        },
                        config=config,
                    )
                except Exception as e:
                    err = f"调用失败：{e}"
                    st.error(err)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": err}
                    )
                    st.stop()

            response = result.get("response", "无响应")
            st.markdown(response)

            msg_data: dict = {"role": "assistant", "content": response}
            if result.get("sql"):
                msg_data["sql"] = result["sql"]
                with st.expander("查看 SQL"):
                    st.code(result["sql"], language="sql")
            if result.get("query_result"):
                msg_data["data"] = _json_safe(result["query_result"])
                st.dataframe(result["query_result"])

            st.session_state.messages.append(msg_data)
