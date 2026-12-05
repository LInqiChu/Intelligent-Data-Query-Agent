"""DSL2SQL compiler unit tests — does not call the LLM."""

from src.models.dsl import Filter, FilterOp, QueryDSL, TimeGrain


class TestDSL2SQLCompiler:
    def test_daily_gmv_with_filter(self, compiler):
        dsl = QueryDSL(
            metric_id="gmv_total",
            dimensions=["category_l1"],
            time_range=("2024-10-01", "2024-10-31"),
            time_grain=TimeGrain.DAY,
            filters=[Filter(field="province", op=FilterOp.EQ, value="Zhejiang")],
        )
        sql = compiler.compile(dsl)

        assert "SUM(sales_amount)" in sql
        assert "DATE_TRUNC('day', order_date)" in sql
        assert "GROUP BY" in sql
        assert "category_l1" in sql
        assert "province = 'Zhejiang'" in sql
        assert "LIMIT 100" in sql

    def test_time_grain_auto_groupby(self, compiler):
        """Bad case: a time_grain must add GROUP BY."""
        dsl = QueryDSL(
            metric_id="gmv_total",
            time_grain=TimeGrain.DAY,
            time_range=("2024-10-01", "2024-10-31"),
        )
        sql = compiler.compile(dsl)
        assert "GROUP BY DATE_TRUNC('day', order_date)" in sql

    def test_new_user_builtin_filter(self, compiler):
        """The new-customer metric injects is_new_user=true automatically."""
        dsl = QueryDSL(
            metric_id="new_user_count",
            time_range=("2024-10-01", "2024-10-31"),
        )
        sql = compiler.compile(dsl)
        assert "is_new_user = true" in sql

    def test_order_count(self, compiler):
        dsl = QueryDSL(
            metric_id="order_count",
            dimensions=["province"],
            time_range=("2024-01-01", "2024-12-31"),
        )
        sql = compiler.compile(dsl)
        assert "COUNT(DISTINCT order_id)" in sql
        assert "province" in sql

    def test_order_by_date_maps_to_day_alias(self, compiler):
        """Models often write ORDER BY date while the SELECT alias is day."""
        from src.models.dsl import OrderBy

        dsl = QueryDSL(
            metric_id="gmv_total",
            time_range=("2024-10-01", "2024-10-31"),
            time_grain=TimeGrain.DAY,
            order_by=OrderBy(field="date", direction="asc"),
        )
        sql = compiler.compile(dsl)
        assert "ORDER BY day asc" in sql
        assert "ORDER BY date" not in sql
