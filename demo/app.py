"""Streamlit demo — multi-turn clarification and session history (archive / read-only replay)."""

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
st.title("📊 DataAgent — Guided data queries")

# ---------- session_state ----------
if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []
if "graph" not in st.session_state:
    st.session_state.graph = build_graph()
if "view_mode" not in st.session_state:
    # "live" = active chat; "history" = read-only replay
    st.session_state.view_mode = "live"
if "viewing_history" not in st.session_state:
    st.session_state.viewing_history = None  # history record currently on screen


def _json_safe(obj):
    """Turn timestamps and other non-JSON values into strings so they can be saved."""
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
    """Archive the current messages. Returns the file path, or None when there is nothing to save."""
    if not st.session_state.messages:
        return None

    now = datetime.now()
    session_id = st.session_state.thread_id
    first_user = next(
        (m["content"] for m in st.session_state.messages if m.get("role") == "user"),
        "Empty session",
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
    """End the current session: archive, clear messages, mint a new thread_id, and return to live mode."""
    saved = save_current_session()
    st.session_state.messages = []
    st.session_state.thread_id = str(uuid.uuid4())
    st.session_state.view_mode = "live"
    st.session_state.viewing_history = None
    if saved:
        st.toast(f"Session archived: {saved.name}")
    else:
        st.toast("No messages yet. Started a new session.")


def render_messages(messages: list[dict]) -> None:
    for msg in messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg.get("content", ""))
            if msg.get("sql"):
                with st.expander("View SQL"):
                    st.code(msg["sql"], language="sql")
            if msg.get("data"):
                st.dataframe(msg["data"])


# ---------- sidebar ----------
with st.sidebar:
    st.subheader("Current session")
    st.caption(f"Session: `{st.session_state.thread_id[:8]}…`")
    st.caption(
        "Mode: "
        + ("Read-only history" if st.session_state.view_mode == "history" else "Active")
    )

    if st.button("End current session", use_container_width=True, type="primary"):
        end_current_session()
        st.rerun()

    if st.button("New chat (do not archive)", use_container_width=True):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.session_state.view_mode = "live"
        st.session_state.viewing_history = None
        st.rerun()

    if st.session_state.view_mode == "history":
        if st.button("Back to current session", use_container_width=True):
            st.session_state.view_mode = "live"
            st.session_state.viewing_history = None
            st.rerun()

    st.markdown("---")
    st.subheader("History")
    history_files = list_history_files()
    if not history_files:
        st.caption("No ended sessions yet")
    else:
        for path in history_files:
            try:
                meta = load_history(path)
            except Exception:
                continue
            label = f"{meta.get('ended_at', path.stem)} · {meta.get('title', path.name)}"
            if st.button(label, key=f"hist_{path.name}", use_container_width=True):
                # Read-only: do not write messages, change thread_id, or inject into the model context
                st.session_state.view_mode = "history"
                st.session_state.viewing_history = meta
                st.rerun()

    st.markdown("---")
    st.markdown("**Example questions:**")
    st.markdown("- daily GMV for October 2024")
    st.markdown("- new customers in Zhejiang by category")
    st.markdown("- show GMV (triggers clarification)")
    st.caption("Data range: 2024-01-01 ~ 2025-06-30")


# ---------- main: read-only history or the live session ----------
if st.session_state.view_mode == "history" and st.session_state.viewing_history:
    hist = st.session_state.viewing_history
    st.info(
        f"Read-only history · {hist.get('ended_at', '')} · {hist.get('title', '')}  \n"
        "This transcript is not sent to the model, and you cannot continue the chat."
    )
    render_messages(hist.get("messages", []))
else:
    render_messages(st.session_state.messages)

    config = {"configurable": {"thread_id": st.session_state.thread_id}}

    if user_input := st.chat_input("Ask a data question, for example: daily GMV for October 2024"):
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Analyzing..."):
                try:
                    result = st.session_state.graph.invoke(
                        {
                            "user_input": user_input,
                            "messages": [("user", user_input)],
                        },
                        config=config,
                    )
                except Exception as e:
                    err = f"Request failed: {e}"
                    st.error(err)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": err}
                    )
                    st.stop()

            response = result.get("response", "No response")
            st.markdown(response)

            msg_data: dict = {"role": "assistant", "content": response}
            if result.get("sql"):
                msg_data["sql"] = result["sql"]
                with st.expander("View SQL"):
                    st.code(result["sql"], language="sql")
            if result.get("query_result"):
                msg_data["data"] = _json_safe(result["query_result"])
                st.dataframe(result["query_result"])

            st.session_state.messages.append(msg_data)
