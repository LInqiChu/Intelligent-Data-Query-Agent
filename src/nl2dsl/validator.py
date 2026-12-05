"""DSLValidator — business-layer allowlist checks (needs a MetricStore instance)."""

import re
from typing import Optional

from src.dsl2sql.time_parser import TimeParser
from src.metric_store.loader import MetricStore
from src.models.dsl import QueryDSL, TimeGrain

_DAILY_PHRASES = ("every day", "each day", "per day", "by day", "daily")
_DISAMBIGUATORS = ("transaction", "campaign", "promotion", "promo")
_FUZZY_METRIC_WORDS = ("gmv", "sales", "revenue")
_METRIC_KEYWORDS = (
    "campaign sales",
    "promotion gmv",
    "promo gmv",
    "transaction gmv",
    "total gmv",
    "first-time buyers",
    "new customers",
    "new users",
    "order volume",
    "order count",
    "orders",
    "gmv",
    "sales",
    "revenue",
)


class DSLValidationError(Exception):
    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"[{field}] {message}")


class DSLValidator:
    """
    Business checks, called after Pydantic structural validation.
    A Pydantic field_validator cannot see the MetricStore, so the allowlist lives here.
    """

    def __init__(self, time_parser: Optional[TimeParser] = None):
        self.time_parser = time_parser or TimeParser(
            data_range=("2024-01-01", "2025-06-30")
        )

    def validate(
        self,
        dsl: QueryDSL,
        store: MetricStore,
        user_input: Optional[str] = None,
    ) -> QueryDSL:
        if dsl.needs_clarification:
            return dsl

        metric = store.get_metric(dsl.metric_id)
        if metric is None:
            return self._mark_clarification(
                dsl, f"Metric '{dsl.metric_id}' was not found. Check the metric name."
            )

        allowed = set(store.get_allowed_dimensions(dsl.metric_id))
        illegal = set(dsl.dimensions) - allowed
        if illegal:
            return self._mark_clarification(
                dsl,
                f"Dimension {illegal} is not valid for '{metric.name}'. "
                f"Allowed dimensions: {allowed}",
            )

        all_fields = allowed | {metric.time_field}
        for f in dsl.filters:
            if f.field not in all_fields:
                return self._mark_clarification(
                    dsl, f"Filter field '{f.field}' does not exist."
                )

        # Fill or check time. Models often return time_range=[], which Pydantic stores as None.
        dsl = self._ensure_time_range(dsl, user_input)

        if not dsl.ambiguous_metrics and not dsl.needs_clarification:
            # Synonym ambiguity is more reliable on the user's text; metric_id itself is usually unique.
            text = user_input or dsl.metric_id
            text_l = text.lower()
            # Clarify only when the user text hits more than one synonym metric.
            from_text = store.match_synonym(_extract_metric_keyword(text))
            if len(from_text) > 1 and not any(kw in text_l for kw in _DISAMBIGUATORS):
                # The user used a vague word such as GMV or sales.
                fuzzy = any(k in text_l for k in _FUZZY_METRIC_WORDS)
                if (
                    fuzzy
                    and "campaign" not in text_l
                    and "transaction" not in text_l
                ):
                    return QueryDSL(
                        **dsl.model_dump(
                            exclude={"needs_clarification", "ambiguous_metrics"}
                        ),
                        needs_clarification=True,
                        clarification_question=(
                            "More than one metric matches. "
                            "Do you mean Transaction GMV or Campaign GMV?"
                        ),
                        ambiguous_metrics=[c.id for c in from_text],
                    )

        return dsl

    def _ensure_time_range(
        self, dsl: QueryDSL, user_input: Optional[str]
    ) -> QueryDSL:
        if dsl.time_range is not None:
            return dsl

        if user_input:
            parsed, needs = self.time_parser.parse(user_input)
            if parsed and not needs:
                data = dsl.model_dump()
                data["time_range"] = parsed
                if _wants_daily(user_input):
                    data["time_grain"] = TimeGrain.DAY
                return QueryDSL(**data)

        return self._mark_clarification(
            dsl,
            "No clear time range was found. Add one, for example: daily GMV for October 2024",
        )

    @staticmethod
    def _mark_clarification(dsl: QueryDSL, question: str) -> QueryDSL:
        return QueryDSL(
            **dsl.model_dump(
                exclude={"needs_clarification", "clarification_question"}
            ),
            needs_clarification=True,
            clarification_question=question,
        )


def _wants_daily(user_input: str) -> bool:
    text = user_input.lower()
    return any(re.search(rf"\b{re.escape(phrase)}\b", text) for phrase in _DAILY_PHRASES)


def _extract_metric_keyword(text: str) -> str:
    lowered = text.lower()
    for kw in _METRIC_KEYWORDS:
        if kw in lowered:
            return kw
    return text
