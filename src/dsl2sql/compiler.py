"""DSL2SQL 模板编译器 — SQL 100% 代码生成，无 LLM 参与"""

from src.metric_store.loader import Metric, MetricStore
from src.models.dsl import Filter, FilterOp, QueryDSL, TimeGrain


class DSL2SQLCompiler:
    def __init__(self, store: MetricStore):
        self.store = store

    def compile(self, dsl: QueryDSL) -> str:
        metric = self.store.get_metric(dsl.metric_id)
        if metric is None:
            raise ValueError(f"Unknown metric: {dsl.metric_id}")

        select_parts: list[str] = []
        group_by_parts: list[str] = []

        if dsl.time_grain:
            time_expr = self._time_trunc(metric.time_field, dsl.time_grain)
            select_parts.append(f"{time_expr} AS {dsl.time_grain.value}")
            group_by_parts.append(time_expr)

        for dim in dsl.dimensions:
            select_parts.append(dim)
            group_by_parts.append(dim)

        select_parts.append(f"{metric.formula} AS \"{metric.name}\"")

        where_clauses: list[str] = []
        if dsl.time_range:
            where_clauses.append(
                f"{metric.time_field} BETWEEN '{dsl.time_range[0]}' AND '{dsl.time_range[1]}'"
            )
        for f in dsl.filters:
            where_clauses.append(self._compile_filter(f))
        for bf in metric.builtin_filters:
            where_clauses.append(self._compile_filter_obj(bf))

        sql = f"SELECT {', '.join(select_parts)}"
        sql += f"\nFROM {metric.source_table}"
        if where_clauses:
            sql += f"\nWHERE {' AND '.join(where_clauses)}"
        if group_by_parts:
            sql += f"\nGROUP BY {', '.join(group_by_parts)}"

        order_clause = self._resolve_order_by(dsl, metric)
        sql += f"\n{order_clause}"
        sql += f"\nLIMIT {dsl.limit}"
        return sql

    def _resolve_order_by(self, dsl: QueryDSL, metric: Metric) -> str:
        """
        将 order_by 映射到真实可选列。
        常见幻觉：LLM 写 ORDER BY date，但 time_grain=day 时别名是 day。
        """
        time_alias = dsl.time_grain.value if dsl.time_grain else None
        allowed = set(dsl.dimensions)
        if time_alias:
            allowed.add(time_alias)
        allowed.add(metric.time_field)

        def _order_expr(field: str, direction: str) -> str:
            if field == metric.name:
                return f'ORDER BY "{metric.name}" {direction}'
            return f"ORDER BY {field} {direction}"

        if dsl.order_by:
            field = dsl.order_by.field
            direction = dsl.order_by.direction

            # date / order_date / day 等 → 映射到 time_grain 别名或真实时间字段
            if field in {"date", "order_date", "time", "day", "week", "month"}:
                field = time_alias or metric.time_field

            if field == metric.name or field in allowed:
                return _order_expr(field, direction)

            # 非法字段兜底
            if time_alias:
                return f"ORDER BY {time_alias} ASC"
            return f'ORDER BY "{metric.name}" DESC'

        # 默认：有时间粒度按时间升序，否则按指标降序
        if time_alias:
            return f"ORDER BY {time_alias} ASC"
        return f'ORDER BY "{metric.name}" DESC'

    @staticmethod
    def _time_trunc(field: str, grain: TimeGrain) -> str:
        mapping = {
            TimeGrain.DAY: f"DATE_TRUNC('day', {field})",
            TimeGrain.WEEK: f"DATE_TRUNC('week', {field})",
            TimeGrain.MONTH: f"DATE_TRUNC('month', {field})",
        }
        return mapping[grain]

    @staticmethod
    def _compile_filter(f: Filter) -> str:
        if f.op == FilterOp.IN:
            values = ", ".join(f"'{v}'" for v in f.value)
            return f"{f.field} IN ({values})"
        if f.op == FilterOp.BETWEEN:
            return f"{f.field} BETWEEN '{f.value[0]}' AND '{f.value[1]}'"
        return f"{f.field} {f.op.value} '{f.value}'"

    @staticmethod
    def _compile_filter_obj(bf) -> str:
        return f"{bf.field} {bf.op} {bf.value}"
