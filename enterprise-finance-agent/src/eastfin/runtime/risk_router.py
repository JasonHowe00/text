from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

from eastfin.model.cases import Case


DEFAULT_RISK_POLICY: dict[str, Any] = {
    "im_alert_risk": 0.8,
    "active_case_risk": 0.5,
    "background_review_risk": 0.3,
    "require_materiality": True,
}


@dataclass(frozen=True, slots=True)
class RouteDecision:
    case_id: str
    metric: str
    entity: str
    period: str
    segment: str
    primary_route: str
    routes: tuple[str, ...]
    risk_score: float
    severity: str
    material: bool
    high_risk: bool
    reasons: tuple[str, ...]
    im_alert: bool


class RiskRouter:
    def __init__(
        self,
        policy: Mapping[str, Any] | None = None,
    ) -> None:
        policy = dict(policy or {})
        self.default = {
            **DEFAULT_RISK_POLICY,
            **dict(policy.get("default", {})),
        }
        self.by_metric = {
            str(metric): dict(overrides)
            for metric, overrides in dict(policy.get("by_metric", {})).items()
        }

    def decide(self, case: Case) -> RouteDecision:
        thresholds = {
            **self.default,
            **self.by_metric.get(case.metric, {}),
        }
        im_threshold = float(thresholds["im_alert_risk"])
        case_threshold = float(thresholds["active_case_risk"])
        background_threshold = float(thresholds["background_review_risk"])
        require_materiality = bool(thresholds["require_materiality"])

        risk = case.risk_score
        severity = max(
            (finding.severity for finding in case.findings if finding.kind != "matched"),
            default="low",
        )
        material = any(
            finding.kind != "matched" and finding.is_material
            for finding in case.findings
        )
        if require_materiality and not material:
            eligible = risk >= background_threshold
            routes: list[str] = []
            reasons: list[str] = []
            if eligible:
                routes.append("background_review")
                reasons.append("materiality requirement not met; routed to background review")
            else:
                routes.append("no_action")
                reasons.append("below background review threshold")
        else:
            routes = []
            reasons = []
            if risk >= im_threshold:
                routes.append("im_alert")
                reasons.append("risk score above IM alert threshold")
            if risk >= case_threshold:
                routes.append("active_case")
                reasons.append("risk score above active case threshold")
            if risk >= background_threshold:
                routes.append("background_review")
                reasons.append("risk score above background review threshold")
            if not routes:
                routes.append("no_action")
                reasons.append("below all routing thresholds")

        primary = routes[0] if routes else "no_action"
        return RouteDecision(
            case_id=case.case_id,
            metric=case.metric,
            entity=case.entity,
            period=case.period,
            segment=case.segment,
            primary_route=primary,
            routes=tuple(routes),
            risk_score=risk,
            severity=severity,
            material=material,
            high_risk=case.high_risk,
            reasons=tuple(reasons),
            im_alert="im_alert" in routes,
        )

    def decide_many(self, cases: Iterable[Case]) -> list[RouteDecision]:
        return [self.decide(case) for case in cases]
