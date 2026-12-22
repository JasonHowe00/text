from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Iterable, Mapping

from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.model.cases import Case
from eastfin.service.case_service import CaseService
from eastfin.verification.engine import VerificationReport


@dataclass(frozen=True, slots=True)
class PlanStep:
    step_id: str
    phase: str
    objective: str
    owner_role: str
    inputs: tuple[str, ...] = field(default_factory=tuple)
    gate: str | None = None
    requires_human_approval: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ReviewPlan:
    run_id: str
    strategy: str
    scope: str
    steps: tuple[PlanStep, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "strategy": self.strategy,
            "scope": self.scope,
            "steps": [step.to_dict() for step in self.steps],
        }


class PlanAndSolvePlanner:
    """Deterministic plan-then-execute orchestration over verified cases.

    The planner only decides what evidence to gather and which gates to open.
    All calculations stay in the existing deterministic core and services.
    """

    STRATEGY = "plan_and_solve"

    _STEPS = (
        PlanStep(
            step_id="plan",
            phase="plan",
            objective="Define the verification scope, pinned inputs, and review gates.",
            owner_role="investigator",
            inputs=("rules", "source_records", "cases"),
        ),
        PlanStep(
            step_id="discover",
            phase="evidence",
            objective="Collect raw snapshot hashes and canonical evidence for every scope.",
            owner_role="investigator",
            inputs=("raw_snapshot", "canonical_records"),
        ),
        PlanStep(
            step_id="execute",
            phase="rules",
            objective="Execute enabled verification rules across paired sources.",
            owner_role="investigator",
            inputs=("rules", "source_records"),
        ),
        PlanStep(
            step_id="attribute",
            phase="root_cause",
            objective="Map evidence signals to curated root causes and contributing factors.",
            owner_role="investigator",
            inputs=("findings", "root_cause_taxonomy"),
        ),
        PlanStep(
            step_id="score",
            phase="confidence",
            objective="Score composite confidence from source quality, reconciliation, evidence, rules, and calibrated model.",
            owner_role="investigator",
            inputs=("cases", "report", "weights"),
        ),
        PlanStep(
            step_id="propose",
            phase="conclusion",
            objective="Draft a structured conclusion with evidence references, confidence, and remaining gaps.",
            owner_role="investigator",
            inputs=("cases", "findings", "confidence"),
            gate="case_proposed",
            requires_human_approval=True,
        ),
        PlanStep(
            step_id="review",
            phase="review",
            objective="Challenge evidence and confidence; mark a case reviewed or route it back.",
            owner_role="reviewer",
            inputs=("cases", "findings", "confidence", "audit"),
            gate="case_reviewed",
            requires_human_approval=True,
        ),
        PlanStep(
            step_id="approve",
            phase="approval",
            objective="Approve high-risk cases under segregation of duties and archive the outcome.",
            owner_role="approver",
            inputs=("cases", "audit"),
            gate="case_approved",
            requires_human_approval=True,
        ),
    )

    def plan(self, cases: Iterable[Case], report: VerificationReport) -> ReviewPlan:
        case_list = tuple(cases)
        scope = self._scope(case_list, report)
        steps = list(self._STEPS)

        if not case_list:
            steps.append(
                PlanStep(
                    step_id="archive-clear",
                    phase="archive",
                    objective="Verify that no anomalous cases require review and record the clear result.",
                    owner_role="investigator",
                    inputs=("audit",),
                    gate="result_archived",
                )
            )
        else:
            for case in sorted(case_list, key=lambda item: item.case_id):
                steps.append(
                    PlanStep(
                        step_id=f"case-{case.case_id}",
                        phase=case.status.value,
                        objective=(f"Resolve {case.metric} for {case.entity}/{case.period}/{case.segment} "
                                   f"with primary root cause {case.primary_root_cause or 'to be attributed'}."),
                        owner_role="investigator" if not case.high_risk else "reviewer",
                        inputs=(case.case_id, "findings", "confidence", "audit"),
                        gate="case_approved" if case.high_risk else "background_queued",
                        requires_human_approval=case.high_risk,
                    )
                )

        return ReviewPlan(
            run_id=report.run_id,
            strategy=self.STRATEGY,
            scope=scope,
            steps=tuple(steps),
        )

    def solve(
        self,
        cases: Iterable[Case],
        report: VerificationReport,
        *,
        service: CaseService | None = None,
        analyzer: Any = None,
        scorer: ConfidenceScorer | None = None,
    ) -> dict[str, Any]:
        """Execute the plan through the existing case service and scoring seams."""
        service = service or CaseService()
        ordered = service.group_cases(report)
        if analyzer is not None:
            service.apply_root_causes(ordered, analyzer)
        if scorer is not None:
            service.apply_confidence(ordered, report, scorer)
        milestones = [
            {
                "case_id": case.case_id,
                "status": case.status.value,
                "primary_root_cause": case.primary_root_cause,
                "contributing_causes": list(case.contributing_causes),
                "confidence_score": case.confidence_score,
                "high_risk": case.high_risk,
            }
            for case in sorted(ordered, key=lambda item: item.case_id)
        ]
        return {
            "strategy": self.STRATEGY,
            "plan": self.plan(ordered, report).to_dict(),
            "milestones": milestones,
        }

    @staticmethod
    def _scope(cases: tuple[Case, ...], report: VerificationReport) -> str:
        metrics = sorted({finding.metric for finding in report.findings})
        entities = sorted({case.entity for case in cases})
        periods = sorted({case.period for case in cases})
        segments = sorted({case.segment for case in cases})
        return (
            f"metrics={'|'.join(metrics) or 'none'};"
            f"entities={'|'.join(entities) or 'none'};"
            f"periods={'|'.join(periods) or 'none'};"
            f"segments={'|'.join(segments) or 'none'}"
        )
