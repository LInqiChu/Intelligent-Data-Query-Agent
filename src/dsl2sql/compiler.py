"""DSL2SQL template compiler — SQL is generated entirely in code, with no LLM involved."""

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
        Map order_by onto a real selectable column.
        A common hallucination is ORDER BY date when time_grain=day, whose alias is day.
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

            # date / order_date / day and similar names map to the time_grain alias or the real time column.
            if field in {"date", "order_date", "time", "day", "week", "month"}:
                field = time_alias or metric.time_field

            if field == metric.name or field in allowed:
                return _order_expr(field, direction)

            # Fall back when the field is not selectable.
            if time_alias:
                return f"ORDER BY {time_alias} ASC"
            return f'ORDER BY "{metric.name}" DESC'

        # Default: ascending time when a grain is set, otherwise descending metric.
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
