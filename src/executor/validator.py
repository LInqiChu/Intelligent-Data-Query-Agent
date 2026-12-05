"""SQL EXPLAIN pre-check."""

import duckdb


class SQLValidator:
    def validate(self, sql: str, conn: duckdb.DuckDBPyConnection) -> tuple[bool, str]:
        try:
            conn.execute(f"EXPLAIN {sql}")
            return True, ""
        except Exception as e:
            return False, str(e)
