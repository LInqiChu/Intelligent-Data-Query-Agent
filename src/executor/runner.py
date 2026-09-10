"""DuckDB 查询执行 + 结果格式化"""

from pathlib import Path

import duckdb

from src.models.dsl import QueryDSL


class QueryExecutor:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self.conn = duckdb.connect(self.db_path)

    def execute(self, sql: str) -> list[dict]:
        df = self.conn.execute(sql).fetchdf()
        return df.to_dict(orient="records")

    def format_response(self, result: list[dict], dsl: QueryDSL) -> str:
        if not result:
            return "查询完成，但未找到符合条件的数据。"

        summary = f"共 {len(result)} 行结果。"
        headers = list(result[0].keys())
        header_line = " | ".join(headers)
        sep_line = " | ".join("---" for _ in headers)
        rows = []
        for row in result[:5]:
            rows.append(" | ".join(str(row[h]) for h in headers))

        preview = "\n".join([header_line, sep_line] + rows)
        if len(result) > 5:
            preview += f"\n... 还有 {len(result) - 5} 行"

        return f"{summary}\n\n{preview}"

    def get_data_date_range(self) -> tuple[str, str]:
        row = self.conn.execute(
            "SELECT MIN(order_date)::VARCHAR, MAX(order_date)::VARCHAR FROM orders"
        ).fetchone()
        return row[0], row[1]

    def close(self) -> None:
        self.conn.close()
