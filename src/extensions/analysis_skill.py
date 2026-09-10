"""
L3 分析 Skill 扩展接口（本 POC 仅定义接口，不实现）。

后续迭代可在稳定 L2 取数之上对接：
  - 异常检测
  - 维度归因
  - 自动报告生成
"""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class Anomaly:
    date: str
    value: float
    expected_range: tuple[float, float]
    severity: str  # "high" | "medium"


@dataclass
class Contribution:
    dimension_value: str
    change_amount: float
    contribution_pct: float


@runtime_checkable
class AnalysisSkill(Protocol):
    """L3 分析 Skill 扩展接口 — 本 POC 不实现，仅预留 Protocol 定义"""

    def detect_anomaly(self, time_series: list[dict]) -> list[Anomaly]:
        """异常检测：识别时序数据中的峰值/低谷/异常波动"""
        ...

    def dimension_attribution(
        self,
        metric_id: str,
        time_range: tuple[str, str],
        dimension: str,
    ) -> list[Contribution]:
        """维度归因：计算各维度值对指标变化的贡献度"""
        ...

    def generate_report(self, analysis_results: dict) -> str:
        """报告生成：将分析结果输出为 Markdown 格式报告"""
        ...
