from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping

from eastfin.model.cases import Case
from eastfin.verification.engine import VerificationReport


DEFAULT_WEIGHTS = {
    "source_quality": 0.20,
    "reconciliation_result": 0.30,
    "evidence_completeness": 0.25,
    "rule_coverage": 0.15,
    "model_confidence": 0.10,
}


@dataclass(frozen=True, slots=True)
class ConfidenceResult:
    score: float
    components: dict[str, float]
    weights: dict[str, float]


class ConfidenceScorer:
    def __init__(
        self,
        weights: Mapping[str, float] | None = None,
        source_quality: Mapping[str, float] | None = None,
        required_evidence_count: int = 4,
        default_source_quality: float = 0.92,
        base_model_confidence: float = 0.80,
    ) -> None:
        self.weights = dict(weights or DEFAULT_WEIGHTS)
        self.source_quality = dict(source_quality or {})
        self.required_evidence_count = required_evidence_count
        self.default_source_quality = default_source_quality
        self.base_model_confidence = base_model_confidence

    def score(self, case: Case, report: VerificationReport) -> ConfidenceResult:
        findings = case.findings
        if not findings:
            result = ConfidenceResult(0.0, {}, dict(self.weights))
        else:
            components = self._components(case, report)
            score = sum(
                components[name] * self.weights.get(name, 0.0) for name in components
            )
            result = ConfidenceResult(round(max(0.0, min(score, 1.0)), 4), components, dict(self.weights))
        case.confidence_score = result.score
        case.confidence_components = result.components
        return result

    def _components(self, case: Case, report: VerificationReport) -> dict[str, float]:
        findings = case.findings
        anomalous = [item for item in findings if item.kind != "matched"]
        sources = {
            item.source_a
            for item in findings
            if item.source_a
        } | {
            item.source_b
            for item in findings
            if item.source_b
        }
        source_quality_values = [
            self.source_quality.get(source, self.default_source_quality)
            for source in sorted(sources)
        ]
        source_quality = (
            sum(source_quality_values) / len(source_quality_values)
            if source_quality_values
            else self.default_source_quality
        )
        if anomalous:
            risk = sum(float(item.risk_score) for item in anomalous) / len(anomalous)
            reconciliation_result = max(0.0, 1.0 - risk)
        else:
            reconciliation_result = 1.0
        evidence_completeness = min(
            len(case.evidence_record_ids) / max(self.required_evidence_count, 1),
            1.0,
        )
        matched_count = len([item for item in findings if item.kind == "matched"])
        rule_coverage = (matched_count / len(findings)) if findings else 1.0
        model_confidence = self.base_model_confidence * evidence_completeness
        return {
            "source_quality": round(source_quality, 4),
            "reconciliation_result": round(reconciliation_result, 4),
            "evidence_completeness": round(evidence_completeness, 4),
            "rule_coverage": round(rule_coverage, 4),
            "model_confidence": round(model_confidence, 4),
        }

