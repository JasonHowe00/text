from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping

from eastfin.audit.audit_trail import AuditTrail
from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.model.cases import Case
from eastfin.reasoning.root_cause import RootCauseAnalyzer
from eastfin.verification.engine import VerificationReport


@dataclass(frozen=True, slots=True)
class ReflectionPoint:
    claim: str
    supported: bool
    evidence: tuple[str, ...] = field(default_factory=tuple)
    note: str = ""
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CaseReflection:
    case_id: str
    supported: bool
    points: tuple[ReflectionPoint, ...] = field(default_factory=tuple)
    confidence_assessment: str = "needs_review"
    gaps: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "supported": self.supported,
            "confidence_assessment": self.confidence_assessment,
            "gaps": list(self.gaps),
            "points": [point.to_dict() for point in self.points],
        }


@dataclass(frozen=True, slots=True)
class ReflectionResult:
    run_id: str
    case_reflections: tuple[CaseReflection, ...] = field(default_factory=tuple)
    aggregate_supported: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "aggregate_supported": self.aggregate_supported,
            "case_reflections": [reflection.to_dict() for reflection in self.case_reflections],
        }


class ReflectionRunner:
    """Challenge every claimed conclusion against the observable evidence seam."""

    def __init__(
        self,
        analyzer: RootCauseAnalyzer | None = None,
        weights: Mapping[str, float] | None = None,
    ) -> None:
        self._analyzer = analyzer or RootCauseAnalyzer()
        self._weights = dict(weights or ConfidenceScorer().weights)

    def evaluate(
        self,
        cases: Iterable[Case],
        report: VerificationReport,
        audit: AuditTrail | None = None,
    ) -> ReflectionResult:
        curated_codes = {definition.code for definition in self._analyzer.taxonomy.definitions}
        reflections: list[CaseReflection] = []
        for case in sorted(cases, key=lambda item: item.case_id):
            points = self._points(case, report, audit, curated_codes)
            supported = all(point.supported or not point.required for point in points)
            gaps = tuple(point.claim for point in points if not point.supported and point.required)
            assessment = self._assess(case, supported, gaps)
            reflections.append(
                CaseReflection(
                    case_id=case.case_id,
                    supported=supported,
                    points=tuple(points),
                    confidence_assessment=assessment,
                    gaps=gaps,
                )
            )
        return ReflectionResult(
            run_id=report.run_id,
            case_reflections=tuple(reflections),
            aggregate_supported=bool(reflections) and all(reflection.supported for reflection in reflections),
        )

    def _points(
        self,
        case: Case,
        report: VerificationReport,
        audit: AuditTrail | None,
        curated_codes: set[str],
    ) -> list[ReflectionPoint]:
        anomalous_findings = [finding for finding in case.findings if finding.kind != "matched"]
        requires_cause = case.is_anomalous()
        is_clean = not requires_cause and bool(case.findings)
        candidate_codes: set[str] = set()
        cause_evidence: dict[str, list[str]] = {}
        for finding in case.findings:
            codes = {candidate.code for candidate in self._analyzer.analyze(finding)}
            candidate_codes.update(codes)
            for code in codes:
                cause_evidence.setdefault(code, []).append(finding.finding_id)

        points: list[ReflectionPoint] = [
            ReflectionPoint(
                claim=f"Case {case.case_id} has a verifiable anomaly state: anomalous or confirmed clean.",
                supported=bool(anomalous_findings) or is_clean,
                evidence=tuple(finding.finding_id for finding in anomalous_findings),
                required=requires_cause,
            ),
            ReflectionPoint(
                claim=f"Primary root cause for {case.case_id} belongs to the curated taxonomy.",
                supported=(case.primary_root_cause in curated_codes) or is_clean,
                evidence=(case.primary_root_cause,) if case.primary_root_cause else (),
                required=requires_cause,
            ),
            ReflectionPoint(
                claim=f"Primary root cause for {case.case_id} is supported by at least one finding.",
                supported=(case.primary_root_cause in candidate_codes) or is_clean,
                evidence=tuple(cause_evidence.get(case.primary_root_cause, ())),
                required=requires_cause,
            ),
            ReflectionPoint(
                claim=f"Every contributing cause for {case.case_id} is supported by findings.",
                supported=set(case.contributing_causes).issubset(candidate_codes) or is_clean,
                evidence=tuple(
                    finding_id
                    for code in sorted(case.contributing_causes)
                    for finding_id in cause_evidence.get(code, ())
                ),
                required=requires_cause,
            ),
            ReflectionPoint(
                claim=f"Confidence score for {case.case_id} is within [0, 1].",
                supported=0.0 <= case.confidence_score <= 1.0,
                evidence=(str(case.confidence_score),),
            ),
            ReflectionPoint(
                claim=f"Confidence components for {case.case_id} match configured weights.",
                supported=set(case.confidence_components) == set(self._weights),
                evidence=tuple(sorted(set(case.confidence_components))),
            ),
            ReflectionPoint(
                claim=f"High-risk flag for {case.case_id} matches material findings.",
                supported=case.high_risk == self._expected_high_risk(case),
                evidence=tuple(
                    finding.finding_id
                    for finding in case.findings
                    if finding.is_material and (finding.severity == "high" or float(finding.risk_score) >= 0.9)
                ),
            ),
        ]

        if audit is not None:
            entries = [entry for entry in audit.entries if entry.scope_key == case.case_id]
            points.append(
                ReflectionPoint(
                    claim=f"Audit chain for {case.case_id} exists and verifies.",
                    supported=bool(entries) and audit.verify_integrity(),
                    evidence=(
                        ",".join(str(entry.sequence) for entry in entries),
                        audit.verify_integrity().__str__(),
                    ),
                )
            )
        else:
            points.append(
                ReflectionPoint(
                    claim=f"Audit chain for {case.case_id} exists and verifies.",
                    supported=False,
                    evidence=(),
                    note="No audit trail was provided to the reflection runner.",
                )
            )

        key_parts = case.replay_key.split(":") if case.replay_key else []
        points.append(
            ReflectionPoint(
                claim=f"Replay identity for {case.case_id} pins run, metric, entity, period, and segment.",
                supported=len(key_parts) >= 5 and all(key_parts),
                evidence=(case.replay_key,),
            )
        )
        return points

    @staticmethod
    def _expected_high_risk(case: Case) -> bool:
        return any(
            finding.is_material and (finding.severity == "high" or float(finding.risk_score) >= 0.9)
            for finding in case.findings
        )

    @staticmethod
    def _assess(case: Case, supported: bool, gaps: tuple[str, ...]) -> str:
        if not supported:
            return "needs_review"
        if case.confidence_score >= 0.8 and not gaps:
            return "high"
        if case.confidence_score >= 0.6:
            return "medium"
        return "low"
