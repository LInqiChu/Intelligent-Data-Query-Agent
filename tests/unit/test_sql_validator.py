"""SQL EXPLAIN pre-check unit tests — does not call the LLM."""

from src.executor.validator import SQLValidator


class TestSQLValidator:
    def test_valid_sql(self, duckdb_conn):
        validator = SQLValidator()
        ok, err = validator.validate("SELECT 1", duckdb_conn)
        assert ok is True
        assert err == ""

    def test_invalid_sql(self, duckdb_conn):
        validator = SQLValidator()
        ok, err = validator.validate("SELECT * FORM nonexistent", duckdb_conn)
        assert ok is False
        assert err != ""

    def test_valid_query_on_orders(self, duckdb_conn):
        validator = SQLValidator()
        sql = "SELECT category_l1, SUM(sales_amount) FROM orders GROUP BY category_l1"
        ok, err = validator.validate(sql, duckdb_conn)
        assert ok is True
