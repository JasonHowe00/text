from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Iterable

from eastfin.verification.engine import VerificationFinding


class CaseStatus(str, Enum):
    NEW = "new"
    INVESTIGATING = "investigating"
    PROPOSED = "proposed"
    REVIEWED = "reviewed"
    APPROVED = "approved"
    ACTIONED = "actioned"
    ARCHIVED = "archived"


def _case_id_for(metric: str, entity: str, period: str, segment: str) -> str:
    identity = f"{metric}|{entity}|{period}|{segment}"
    return f"case-{uuid.uuid5(uuid.NAMESPACE_URL, identity).hex[:12]}"


ALLOWED_TRANSITIONS = {
    CaseStatus.NEW: {CaseStatus.INVESTIGATING},
    CaseStatus.INVESTIGATING: {CaseStatus.PROPOSED, CaseStatus.NEW},
    CaseStatus.PROPOSED: {CaseStatus.REVIEWED, CaseStatus.INVESTIGATING},
    CaseStatus.REVIEWED: {CaseStatus.APPROVED, CaseStatus.PROPOSED},
    CaseStatus.APPROVED: {CaseStatus.ACTIONED, CaseStatus.REVIEWED},
    CaseStatus.ACTIONED: {CaseStatus.ARCHIVED},
    CaseStatus.ARCHIVED: set(),
}


class LifecycleError(ValueError):
    pass


@dataclass(slots=True)
class Case:
    metric: str
    entity: str
    period: str
    segment: str
    owner_role: str = "investigator"
    case_id: str = field(default_factory=str)
    status: CaseStatus = CaseStatus.NEW
    findings: list[VerificationFinding] = field(default_factory=list)
    evidence_record_ids: set[str] = field(default_factory=set)
    primary_root_cause: str | None = None
    contributing_causes: list[str] = field(default_factory=list)
    confidence_score: float = 0.0
    confidence_components: dict[str, float] = field(default_factory=dict)
    risk_score: float = 0.0
    high_risk: bool = False
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    reviewed_by: str | None = None
    approved_by: str | None = None
    primary_route: str | None = None
    routes: list[str] = field(default_factory=list)
    route_reasons: list[str] = field(default_factory=list)
    im_alert: bool = False
    replay_key: str = ""

    def __post_init__(self) -> None:
        value = self.case_id or _case_id_for(self.metric, self.entity, self.period, self.segment)
        self.case_id = value

    def add_finding(self, finding: VerificationFinding) -> None:
        self.findings.append(finding)
        self.evidence_record_ids.update(finding.evidence_record_ids)
        self.updated_at = datetime.utcnow().isoformat()

    def is_anomalous(self) -> bool:
        return any(
            finding.kind not in {"matched"} for finding in self.findings
        )


class CaseLifecycle:
    """Enforces role-based transitions and no self-approval."""

    @classmethod
    def transition(
        cls, case: Case, target: CaseStatus | str, actor_role: str
    ) -> None:
        target = target if isinstance(target, CaseStatus) else CaseStatus(target)
        allowed = ALLOWED_TRANSITIONS[case.status]
        if target not in allowed:
            raise LifecycleError(
                f"Cannot move from {case.status.value} to {target.value}; "
                f"allowed: {[item.value for item in sorted(allowed, key=lambda x: x.value)]}"
            )
        cls._authorize(case, target, actor_role)
        case.status = target
        case.updated_at = datetime.utcnow().isoformat()
        if target == CaseStatus.REVIEWED:
            case.reviewed_by = actor_role
        if target == CaseStatus.APPROVED:
            case.approved_by = actor_role

    @classmethod
    def _authorize(cls, case: Case, target: CaseStatus, actor_role: str) -> None:
        if actor_role == "auditor":
            raise LifecycleError("Auditors have read-only access and cannot transition cases.")
        if target == CaseStatus.REVIEWED and actor_role not in {"reviewer", "approver"}:
            raise LifecycleError(f"Only reviewer/approver can review; actor is {actor_role!r}.")
        if target == CaseStatus.APPROVED:
            if actor_role != "approver":
                raise LifecycleError(f"Only an approver can approve; actor is {actor_role!r}.")
            if actor_role == case.owner_role or actor_role == case.reviewed_by:
                raise LifecycleError("Self-approval or approval by the reviewer is not allowed.")

