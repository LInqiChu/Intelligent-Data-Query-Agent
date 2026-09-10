"""NL2DSL 生成器 — LLM 调用 + 稳健 JSON 提取"""

from __future__ import annotations

import json
import re
from typing import Optional

from langchain_core.messages import HumanMessage, SystemMessage

from src.llm import get_chat_model
from src.nl2dsl.prompt import (
    CLARIFY_PROMPT,
    RETRY_PROMPT,
    SYSTEM_PROMPT,
    USER_PROMPT,
)


def _normalize_content(content) -> str:
    """兼容 Gemini 返回 str / list[part] 等格式。"""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for p in content:
            if isinstance(p, str):
                parts.append(p)
            elif isinstance(p, dict) and "text" in p:
                parts.append(str(p["text"]))
            elif hasattr(p, "text"):
                parts.append(str(p.text))
            else:
                parts.append(str(p))
        return "".join(parts).strip()
    return str(content).strip()


def _extract_json_text(text: str) -> str:
    """从模型输出中抽出 JSON 对象文本。"""
    text = text.strip()
    if not text:
        raise ValueError("模型返回空内容")

    if text.startswith("```"):
        # ```json ... ``` 或 ``` ... ```
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]

    raise ValueError(f"未找到 JSON 对象: {text[:200]!r}")


def _fallback_clarification(reason: str) -> str:
    """解析失败时返回可走澄清分支的 DSL，避免 Demo 崩溃。"""
    payload = {
        "metric_id": "gmv_total",
        "dimensions": [],
        "filters": [],
        "time_range": None,
        "time_grain": None,
        "order_by": None,
        "limit": 100,
        "needs_clarification": True,
        "clarification_question": (
            f"模型输出解析失败（{reason}）。请换一种更明确的问法，"
            "例如：查2024年10月每天的GMV"
        ),
        "ambiguous_metrics": [],
    }
    return json.dumps(payload, ensure_ascii=False)


class NL2DSLGenerator:
    def __init__(self, model: Optional[str] = None, temperature: float = 0.0):
        self.llm = get_chat_model(model=model, temperature=temperature)

    def generate(
        self,
        user_input: str,
        rag_context: list,
        metric_whitelist: str,
        clarification_answer: Optional[str] = None,
    ) -> str:
        context_text = "\n".join(
            doc.page_content if hasattr(doc, "page_content") else str(doc)
            for doc in rag_context
        )

        system = SYSTEM_PROMPT.format(
            metric_whitelist=metric_whitelist,
            rag_context=context_text or "无",
        )

        user_parts = [USER_PROMPT.format(user_input=user_input)]
        if clarification_answer:
            user_parts.append(
                CLARIFY_PROMPT.format(clarification_answer=clarification_answer)
            )

        messages = [
            SystemMessage(content=system),
            HumanMessage(content="\n".join(user_parts)),
        ]

        last_error = "空响应"
        for attempt in range(2):
            response = self.llm.invoke(messages)
            raw = _normalize_content(response.content)
            try:
                json_text = _extract_json_text(raw)
                json.loads(json_text)  # 预检
                return json_text
            except (json.JSONDecodeError, ValueError) as e:
                last_error = str(e) or "JSONDecodeError"
                # 再试一次：追加更强硬的只输出 JSON 指令
                messages = messages + [
                    HumanMessage(content=RETRY_PROMPT),
                ]

        return _fallback_clarification(last_error)
