from __future__ import annotations

import hashlib
from typing import Iterable

from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.model.cases import Case
from eastfin.reasoning.root_cause import RootCauseAnalyzer
from eastfin.verification.engine import VerificationReport


class CaseService:
    def group_cases(self, report: VerificationReport) -> list[Case]:
        cases_by_key: dict[tuple[str, str, str, str], Case] = {}
        for finding in report.findings:
            key = (finding.metric, finding.entity, finding.period, finding.segment)
            case = cases_by_key.get(key)
            if case is None:
                identity = f"{report.run_id}:{':'.join(key)}"
                case_id = "case-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:12]
                case = Case(
                    case_id=case_id,
                    metric=finding.metric,
                    entity=finding.entity,
                    period=finding.period,
                    segment=finding.segment,
                    owner_role="investigator",
                    replay_key=identity,
                )
                cases_by_key[key] = case
            case.add_finding(finding)
        return [
            cases_by_key[key]
            for key in sorted(cases_by_key, key=lambda item: (item[1], item[2], item[3], item[0]))
        ]

    def apply_root_causes(
        self, cases: Iterable[Case], analyzer: RootCauseAnalyzer
    ) -> None:
        for case in cases:
            causes: list[str] = []
            primary: str | None = None
            for finding in case.findings:
                candidates = analyzer.analyze(finding)
                if not candidates:
                    continue
                causes.extend(candidate.code for candidate in candidates)
                if primary is None:
                    primary = candidates[0].code
            case.primary_root_cause = primary
            case.contributing_causes = sorted(set(causes))
            anomalous = [finding for finding in case.findings if finding.kind != "matched"]
            case.risk_score = (
                max((float(finding.risk_score) for finding in anomalous), default=0.0)
                if anomalous
                else 0.0
            )
            case.high_risk = any(
                finding.kind != "matched"
                and (finding.is_material or finding.severity == "high")
                for finding in case.findings
            )

    def apply_confidence(
        self,
        cases: Iterable[Case],
        report: VerificationReport,
        scorer: ConfidenceScorer,
    ) -> None:
        for case in cases:
            scorer.score(case, report)
