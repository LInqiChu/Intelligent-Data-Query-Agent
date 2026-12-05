"""
L3 analysis skill extension interface. This proof of concept defines the interface only.

Later versions can sit on a stable L2 query path and add:
  - anomaly detection
  - dimension attribution
  - automatic report generation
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
    """L3 analysis skill interface. Not implemented in this proof of concept; the protocol is reserved."""

    def detect_anomaly(self, time_series: list[dict]) -> list[Anomaly]:
        """Find peaks, dips, and unusual swings in a time series."""
        ...

    def dimension_attribution(
        self,
        metric_id: str,
        time_range: tuple[str, str],
        dimension: str,
    ) -> list[Contribution]:
        """Measure how much each dimension value contributed to a metric change."""
        ...

    def generate_report(self, analysis_results: dict) -> str:
        """Render analysis results as a Markdown report."""
        ...
