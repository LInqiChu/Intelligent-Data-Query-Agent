"""DSLValidator allowlist unit tests — does not call the LLM."""

from src.models.dsl import QueryDSL


class TestDSLValidator:
    def test_invalid_metric_id(self, dsl_validator, metric_store):
        dsl = QueryDSL(metric_id="nonexistent_metric")
        result = dsl_validator.validate(dsl, metric_store)
        assert result.needs_clarification is True

    def test_illegal_dimension(self, dsl_validator, metric_store):
        dsl = QueryDSL(metric_id="gmv_total", dimensions=["age_group"])
        result = dsl_validator.validate(dsl, metric_store)
        assert result.needs_clarification is True
        assert "age_group" in result.clarification_question

    def test_valid_dsl_passes(self, dsl_validator, metric_store):
        dsl = QueryDSL(
            metric_id="gmv_total",
            dimensions=["category_l1"],
            time_range=("2024-10-01", "2024-10-31"),
        )
        result = dsl_validator.validate(dsl, metric_store)
        assert result.needs_clarification is False

    def test_empty_time_range_filled_from_user_input(self, dsl_validator, metric_store):
        dsl = QueryDSL(metric_id="gmv_total", time_range=None, time_grain=None)
        result = dsl_validator.validate(
            dsl, metric_store, user_input="daily GMV for October 2024"
        )
        assert result.needs_clarification is False
        assert result.time_range == ("2024-10-01", "2024-10-31")
        assert result.time_grain.value == "day"

    def test_skip_validation_when_already_clarifying(self, dsl_validator, metric_store):
        dsl = QueryDSL(
            metric_id="invalid",
            needs_clarification=True,
            clarification_question="Please confirm the metric",
        )
        result = dsl_validator.validate(dsl, metric_store)
        assert result.needs_clarification is True
