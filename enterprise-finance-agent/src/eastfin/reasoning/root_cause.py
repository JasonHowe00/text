from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from eastfin.verification.engine import VerificationFinding


@dataclass(frozen=True, slots=True)
class RootCauseDefinition:
    code: str
    label: str
    description: str
    triggers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RootCauseCandidate:
    code: str
    label: str
    score: float
    evidence: tuple[str, ...] = field(default_factory=tuple)


class RootCauseTaxonomy:
    def __init__(self, definitions: Iterable[RootCauseDefinition]) -> None:
        self.definitions = list(definitions)
        self._by_trigger: dict[str, list[RootCauseDefinition]] = {}
        for definition in self.definitions:
            for trigger in definition.triggers:
                self._by_trigger.setdefault(trigger, []).append(definition)

    @classmethod
    def from_json(cls, path: str | Path) -> "RootCauseTaxonomy":
        with Path(path).open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        return cls.from_list(payload)

    @classmethod
    def from_list(cls, payload: list[dict[str, Any]]) -> "RootCauseTaxonomy":
        return cls(
            RootCauseDefinition(
                code=str(item["code"]),
                label=str(item["label"]),
                description=str(item["description"]),
                triggers=tuple(item.get("triggers", [])),
            )
            for item in payload
        )


class RootCauseAnalyzer:
    """Maps deterministic verification evidence to curated root causes."""

    def __init__(self, taxonomy: RootCauseTaxonomy | None = None) -> None:
        self.taxonomy = taxonomy or RootCauseTaxonomy(
            [
                RootCauseDefinition(
                    code="duplicate_posting",
                    label="Duplicate posting",
                    description="The same economic event is recorded more than once.",
                    triggers=("duplicate_record",),
                ),
                RootCauseDefinition(
                    code="classification_error",
                    label="Classification error",
                    description="An event is recorded under the wrong segment or account.",
                    triggers=("segment_drift",),
                ),
                RootCauseDefinition(
                    code="timing_difference",
                    label="Timing difference",
                    description="The same event is recognized in different periods.",
                    triggers=("period_shift",),
                ),
                RootCauseDefinition(
                    code="invoice_contract_mismatch",
                    label="Invoice-contract mismatch",
                    description="Invoiced or recognized amounts differ from contract consideration.",
                    triggers=("contract_mismatch",),
                ),
                RootCauseDefinition(
                    code="missing_incomplete_source",
                    label="Missing or incomplete source",
                    description="An expected source record or supporting document is absent.",
                    triggers=("missing_source",),
                ),
                RootCauseDefinition(
                    code="revenue_overstatement",
                    label="Revenue overstatement",
                    description="Reported revenue exceeds substantiated recognized and collected amounts.",
                    triggers=("reported_exceeds_substantiated",),
                ),
                RootCauseDefinition(
                    code="data_quality_defect",
                    label="Data quality defect",
                    description="Evidence is incomplete or low quality and requires human confirmation.",
                    triggers=("low_quality_evidence",),
                ),
            ]
        )

    def analyze(self, finding: VerificationFinding) -> list[RootCauseCandidate]:
        if finding.kind == "matched":
            return []
        matched: list[tuple[str, RootCauseDefinition]] = []
        for trigger in finding.evidence_signals:
            for definition in self.taxonomy._by_trigger.get(trigger, []):
                matched.append((trigger, definition))
        if not matched and finding.kind == "missing_source":
            matched.append(("missing_source", self._definition("missing_incomplete_source")))
        if not matched and finding.kind == "duplicate":
            matched.append(("duplicate_record", self._definition("duplicate_posting")))
        if finding.kind == "amount_mismatch":
            if finding.observed_a > finding.observed_b and finding.metric == "revenue":
                matched.append(("reported_exceeds_substantiated", self._definition("revenue_overstatement")))
            elif not any(trigger for trigger, _ in matched):
                matched.append(("contract_mismatch", self._definition("invoice_contract_mismatch")))
        if not matched:
            matched.append(("low_quality_evidence", self._definition("data_quality_defect")))

        candidates: list[RootCauseCandidate] = []
        seen: set[str] = set()
        for trigger, definition in matched:
            if definition.code in seen:
                continue
            seen.add(definition.code)
            score = 0.95 if trigger in finding.evidence_signals else 0.65
            candidates.append(
                RootCauseCandidate(
                    code=definition.code,
                    label=definition.label,
                    score=score,
                    evidence=(
                        f"finding={finding.finding_id}",
                        f"kind={finding.kind}",
                        f"signal={trigger}",
                    ),
                )
            )
        return sorted(candidates, key=lambda item: item.score, reverse=True)

    def _definition(self, code: str) -> RootCauseDefinition:
        for definition in self.taxonomy.definitions:
            if definition.code == code:
                return definition
        raise KeyError(f"Unknown root-cause code: {code}")

