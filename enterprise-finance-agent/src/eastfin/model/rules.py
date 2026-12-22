from __future__ import annotations

import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class VerificationRule:
    rule_id: str
    name: str
    metric: str
    rule_type: str
    source_a: str | None
    source_b: str | None
    source: str | None
    key_fields: tuple[str, ...]
    amount_field: str
    tolerance: Decimal
    materiality_threshold: Decimal
    severity: str
    enabled: bool
    threshold: Decimal | None = None

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "VerificationRule":
        return cls(
            rule_id=str(value["rule_id"]),
            name=str(value["name"]),
            metric=str(value.get("metric", "revenue")),
            rule_type=str(value["rule_type"]),
            source_a=value.get("source_a"),
            source_b=value.get("source_b"),
            source=value.get("source"),
            key_fields=tuple(value.get("key_fields", [])),
            amount_field=str(value.get("amount_field", "amount")),
            tolerance=_decimal(value.get("tolerance", "0.01")),
            materiality_threshold=_decimal(value.get("materiality_threshold", "0")),
            severity=str(value.get("severity", "medium")),
            enabled=bool(value.get("enabled", True)),
            threshold=_decimal(value["threshold"]) if value.get("threshold") else None,
        )


class RuleLoader:
    @staticmethod
    def from_json(path: str | Path) -> list[VerificationRule]:
        with Path(path).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return [VerificationRule.from_dict(item) for item in payload]


def _decimal(value: Any) -> Decimal:
    if value is None:
        return Decimal("0")
    return Decimal(str(value))

