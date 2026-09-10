"""DSLValidator — 业务层白名单校验（需 MetricStore 实例）"""

from typing import Optional

from src.dsl2sql.time_parser import TimeParser
from src.metric_store.loader import MetricStore
from src.models.dsl import QueryDSL, TimeGrain


class DSLValidationError(Exception):
    def __init__(self, field: str, message: str):
        self.field = field
        self.message = message
        super().__init__(f"[{field}] {message}")


class DSLValidator:
    """
    业务层校验：在 Pydantic 结构校验之后调用。
    Pydantic field_validator 无法访问 MetricStore，白名单校验必须在此完成。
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
                dsl, f"未找到指标 '{dsl.metric_id}'，请确认指标名称。"
            )

        allowed = set(store.get_allowed_dimensions(dsl.metric_id))
        illegal = set(dsl.dimensions) - allowed
        if illegal:
            return self._mark_clarification(
                dsl,
                f"维度 {illegal} 不属于指标「{metric.name}」的合法维度。"
                f"可用维度：{allowed}",
            )

        all_fields = allowed | {metric.time_field}
        for f in dsl.filters:
            if f.field not in all_fields:
                return self._mark_clarification(
                    dsl, f"筛选字段 '{f.field}' 不存在。"
                )

        # 补全 / 校验时间：LLM 常返回 time_range=[] → 已被 Pydantic 收成 None
        dsl = self._ensure_time_range(dsl, user_input)

        if not dsl.ambiguous_metrics:
            # 用用户原文做同义词歧义检测更合理；metric_id 本身通常唯一
            text = user_input or dsl.metric_id
            # 仅当用户文本命中多个同义词指标时澄清
            from_text = store.match_synonym(_extract_metric_keyword(text))
            if len(from_text) > 1 and not any(
                kw in (text or "") for kw in ("交易", "活动", "大促", "促销")
            ):
                # 若用户只说了 GMV/销售额 这类模糊词
                fuzzy = any(k in (text or "") for k in ("GMV", "gmv", "销售额", "成交额"))
                if fuzzy and "活动" not in (text or "") and "交易" not in (text or ""):
                    return QueryDSL(
                        **dsl.model_dump(
                            exclude={"needs_clarification", "ambiguous_metrics"}
                        ),
                        needs_clarification=True,
                        clarification_question="检测到多个匹配指标，请确认是交易GMV还是活动GMV？",
                        ambiguous_metrics=[c.id for c in from_text],
                    )

        return dsl

    def _ensure_time_range(
        self, dsl: QueryDSL, user_input: Optional[str]
    ) -> QueryDSL:
        if dsl.time_range is not None:
            return dsl

        # 尝试从用户原文解析时间
        if user_input:
            # 优先匹配「2024年10月」这类完整片段
            import re

            candidates = [
                user_input,
            ]
            m = re.search(r"\d{4}年\d{1,2}月", user_input)
            if m:
                candidates.insert(0, m.group(0))
            m2 = re.search(r"\d{1,2}月", user_input)
            if m2:
                candidates.append(m2.group(0))
            for c in candidates:
                parsed, needs = self.time_parser.parse(c)
                if parsed and not needs:
                    data = dsl.model_dump()
                    data["time_range"] = parsed
                    # 「每天」补 time_grain
                    if "每天" in user_input or "按日" in user_input:
                        data["time_grain"] = TimeGrain.DAY
                    return QueryDSL(**data)

        return self._mark_clarification(
            dsl,
            "未识别到明确时间范围。请补充，例如：查2024年10月每天的GMV",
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


def _extract_metric_keyword(text: str) -> str:
    for kw in ("GMV", "gmv", "销售额", "成交额", "订单量", "订单数", "新客数", "新客"):
        if kw in text:
            return kw
    return text
