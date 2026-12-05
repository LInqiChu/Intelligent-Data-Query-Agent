"""MetricStore — load and manage the YAML metric allowlist."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import yaml


@dataclass
class MetricFilter:
    field: str
    op: str
    value: str


@dataclass
class Metric:
    id: str
    name: str
    domain: str
    synonyms: list[str]
    formula: str
    source_table: str
    time_field: str
    dimensions: list[str]
    description: str
    builtin_filters: list[MetricFilter] = field(default_factory=list)


class MetricStore:
    def __init__(self, config_path: str | Path):
        self._metrics: dict[str, Metric] = {}
        self._synonym_index: dict[str, list[str]] = {}
        self._load(config_path)

    def _load(self, config_path: str | Path) -> None:
        with open(config_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)

        for item in data.get("metrics", []):
            builtin = [
                MetricFilter(f["field"], f["op"], str(f["value"]))
                for f in item.get("builtin_filters", [])
            ]
            metric = Metric(
                id=item["id"],
                name=item["name"],
                domain=item["domain"],
                synonyms=item.get("synonyms", []),
                formula=item["formula"],
                source_table=item["source_table"],
                time_field=item["time_field"],
                dimensions=item.get("dimensions", []),
                description=item.get("description", ""),
                builtin_filters=builtin,
            )
            self._metrics[metric.id] = metric
            for syn in metric.synonyms:
                self._synonym_index.setdefault(syn.lower(), []).append(metric.id)
            self._synonym_index.setdefault(metric.name.lower(), []).append(metric.id)

    def get_metric(self, metric_id: str) -> Optional[Metric]:
        return self._metrics.get(metric_id)

    def get_all_metric_ids(self) -> list[str]:
        return list(self._metrics.keys())

    def get_allowed_dimensions(self, metric_id: str) -> list[str]:
        metric = self._metrics.get(metric_id)
        return metric.dimensions if metric else []

    def match_synonym(self, text: str) -> list[Metric]:
        ids = self._synonym_index.get(text.lower(), [])
        if not ids:
            ids = self._synonym_index.get(text, [])
        seen = set()
        result = []
        for mid in ids:
            if mid not in seen:
                seen.add(mid)
                m = self._metrics.get(mid)
                if m:
                    result.append(m)
        return result

    def get_whitelist_prompt(self) -> str:
        lines = []
        for m in self._metrics.values():
            dims = ", ".join(m.dimensions)
            syns = ", ".join(m.synonyms)
            lines.append(
                f"- {m.id}: {m.name} (synonyms: {syns}, dimensions: [{dims}], table: {m.source_table})"
            )
        return "\n".join(lines)

    @property
    def all_metrics(self) -> list[Metric]:
        return list(self._metrics.values())
