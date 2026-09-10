"""QueryDSL Pydantic 结构校验单测 — 不调用 LLM"""

import pytest
from pydantic import ValidationError

from src.models.dsl import QueryDSL, TimeGrain


class TestQueryDSLModel:
    def test_valid_dsl(self):
        dsl = QueryDSL(
            metric_id="gmv_total",
            dimensions=["category_l1"],
            time_range=("2024-10-01", "2024-10-31"),
            time_grain=TimeGrain.DAY,
        )
        assert dsl.metric_id == "gmv_total"
        assert dsl.limit == 100

    def test_invalid_date_format(self):
        with pytest.raises(ValidationError):
            QueryDSL(metric_id="gmv_total", time_range=("2024/10/01", "2024-10-31"))

    def test_limit_must_be_positive(self):
        with pytest.raises(ValidationError):
            QueryDSL(metric_id="gmv_total", limit=0)

    def test_clarification_fields(self):
        dsl = QueryDSL(
            metric_id="gmv_total",
            needs_clarification=True,
            ambiguous_metrics=["gmv_total", "gmv_campaign"],
        )
        assert dsl.needs_clarification is True
        assert len(dsl.ambiguous_metrics) == 2

    def test_empty_time_range_list_becomes_none(self):
        """LLM 常返回 time_range: []，应视为未提供而非校验崩溃"""
        dsl = QueryDSL.model_validate(
            {"metric_id": "gmv_total", "time_range": []}
        )
        assert dsl.time_range is None

    def test_empty_order_by_becomes_none(self):
        dsl = QueryDSL.model_validate(
            {"metric_id": "gmv_total", "order_by": {}}
        )
        assert dsl.order_by is None
