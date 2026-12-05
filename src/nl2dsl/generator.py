"""NL2DSL generator — LLM call plus robust JSON extraction."""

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
    """Accept Gemini replies that are a string or a list of parts."""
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
    """Pull the JSON object text out of a model reply."""
    text = text.strip()
    if not text:
        raise ValueError("The model returned an empty response")

    if text.startswith("```"):
        # ```json ... ``` or ``` ... ```
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
        text = text.strip()

    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]

    raise ValueError(f"No JSON object found: {text[:200]!r}")


def _fallback_clarification(reason: str) -> str:
    """When parsing fails, return a DSL that takes the clarification branch so the demo does not crash."""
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
            f"Could not parse the model output ({reason}). "
            "Try a more specific question, for example: daily GMV for October 2024"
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
            rag_context=context_text or "none",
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

        last_error = "empty response"
        for attempt in range(2):
            response = self.llm.invoke(messages)
            raw = _normalize_content(response.content)
            try:
                json_text = _extract_json_text(raw)
                json.loads(json_text)  # preflight
                return json_text
            except (json.JSONDecodeError, ValueError) as e:
                last_error = str(e) or "JSONDecodeError"
                # Retry with a stricter JSON-only instruction.
                messages = messages + [
                    HumanMessage(content=RETRY_PROMPT),
                ]

        return _fallback_clarification(last_error)
