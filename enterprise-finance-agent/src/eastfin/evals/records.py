from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def _utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


class EvalStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class EvalPoint:
    key: str
    label: str
    status: EvalStatus
    detail: str
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "status": self.status.value,
            "detail": self.detail,
            "required": self.required,
        }


@dataclass(frozen=True, slots=True)
class EvalRecord:
    eval_id: str
    run_id: str
    kind: str
    scope: str
    payload: dict[str, Any]
    created_at: str = field(default_factory=_utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class EvalSummary:
    total: int
    passed: int
    failed: int
    unavailable: int
    required_passed: bool
    go_no_go: str

    @classmethod
    def from_points(cls, points: list[EvalPoint]) -> "EvalSummary":
        total = len(points)
        passed = sum(point.status == EvalStatus.PASS for point in points)
        failed = sum(point.status == EvalStatus.FAIL for point in points)
        unavailable = sum(
            point.status == EvalStatus.UNAVAILABLE for point in points
        )
        required = [point for point in points if point.required]
        required_passed = all(
            point.status == EvalStatus.PASS for point in required
        )
        return cls(
            total=total,
            passed=passed,
            failed=failed,
            unavailable=unavailable,
            required_passed=required_passed,
            go_no_go="go" if required_passed and failed == 0 else "no-go",
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
