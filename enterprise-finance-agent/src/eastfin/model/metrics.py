from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable


@dataclass(frozen=True, slots=True)
class MetricDefinition:
    metric_id: str
    name: str
    description: str
    unit: str
    primary_formula: str
    dimensions: tuple[str, ...]
    source_mappings: dict[str, str] = field(default_factory=dict)
    version: str = "1.0"
    formula_version: str = "2026.12.1"


class MetricRegistry:
    def __init__(self, definitions: Iterable[MetricDefinition]) -> None:
        self.definitions = {item.metric_id: item for item in definitions}

    @classmethod
    def from_json(cls, path: str | Path) -> "MetricRegistry":
        with Path(path).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return cls.from_list(payload)

    @classmethod
    def from_list(cls, payload: list[dict[str, Any]]) -> "MetricRegistry":
        definitions = []
        for item in payload:
            definitions.append(
                MetricDefinition(
                    metric_id=str(item["metric_id"]),
                    name=str(item["name"]),
                    description=str(item["description"]),
                    unit=str(item["unit"]),
                    primary_formula=str(item["primary_formula"]),
                    dimensions=tuple(item.get("dimensions", [])),
                    source_mappings=dict(item.get("source_mappings", {})),
                    version=str(item.get("version", "1.0")),
                    formula_version=str(item.get("formula_version", "1.0")),
                )
            )
        return cls(definitions)

    def get(self, metric_id: str) -> MetricDefinition:
        return self.definitions[metric_id]

    def list(self) -> list[MetricDefinition]:
        return [self.definitions[key] for key in sorted(self.definitions)]

    def formula_version(self, metric_id: str) -> str:
        return self.get(metric_id).formula_version

