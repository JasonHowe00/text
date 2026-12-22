from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable, Mapping

from eastfin.model.canonical import SourceRecord, group_records_by
from eastfin.model.rules import VerificationRule
from eastfin.verification.matcher import MatchOutcome, Matcher


@dataclass(frozen=True, slots=True)
class VerificationFinding:
    finding_id: str
    rule_id: str
    rule_name: str
    metric: str
    kind: str
    entity: str
    period: str
    segment: str
    key: str
    observed_a: Decimal
    observed_b: Decimal
    expected: Decimal
    actual: Decimal
    difference: Decimal
    materiality_threshold: Decimal
    is_material: bool
    severity: str
    risk_score: Decimal
    evidence_record_ids: tuple[str, ...]
    evidence_signals: tuple[str, ...]
    source_a: str | None = None
    source_b: str | None = None
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    attributes: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class VerificationReport:
    run_id: str
    rules: tuple[VerificationRule, ...]
    findings: tuple[VerificationFinding, ...] = field(default_factory=tuple)
    generated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def findings_by_kind(self) -> dict[str, list[VerificationFinding]]:
        grouped: dict[str, list[VerificationFinding]] = {}
        for finding in self.findings:
            grouped.setdefault(finding.kind, []).append(finding)
        return grouped


class VerificationEngine:
    """Deterministic rule execution over canonical records."""

    SEVERITY_BASE = {"high": Decimal("0.90"), "medium": Decimal("0.60"), "low": Decimal("0.30")}

    def __init__(self, matcher: Matcher | None = None) -> None:
        self.matcher = matcher or Matcher()

    def run(
        self,
        records: Iterable[SourceRecord],
        rules: Iterable[VerificationRule],
        run_id: str = "default",
    ) -> VerificationReport:
        records = tuple(records)
        rules = tuple(rule for rule in rules if rule.enabled)
        findings: list[VerificationFinding] = []
        for rule in rules:
            if rule.rule_type == "pairwise":
                findings.extend(self._run_pairwise(records, rule))
            elif rule.rule_type == "duplicate":
                findings.extend(self._run_duplicate(records, rule))
            elif rule.rule_type == "policy_threshold":
                findings.extend(self._run_threshold(records, rule))
        return VerificationReport(run_id=run_id, rules=rules, findings=tuple(findings))

    def _run_pairwise(self, records: tuple[SourceRecord, ...], rule: VerificationRule) -> list[VerificationFinding]:
        source_a = rule.source_a or ""
        source_b = rule.source_b or ""
        records_a = self._filter_source(records, source_a)
        records_b = self._filter_source(records, source_b)
        outcomes = self.matcher.pairwise(records_a, records_b, rule.key_fields, rule.amount_field, rule.tolerance)
        findings: list[VerificationFinding] = []
        for outcome in outcomes:
            findings.append(self._pairwise_finding(rule, outcome, len(records_a) + len(records_b)))
        return findings

    def _run_duplicate(self, records: tuple[SourceRecord, ...], rule: VerificationRule) -> list[VerificationFinding]:
        source = rule.source
        source_records = self._filter_source(records, source or "")
        findings: list[VerificationFinding] = []
        for group in self.matcher.duplicate_groups(source_records, rule.key_fields):
            amount = sum((record.amount for record in group), Decimal("0"))
            signals = self._signals(group)
            key_values = self.matcher.key(group[0], rule.key_fields)
            findings.append(
                self._finding(
                    rule=rule,
                    kind="duplicate",
                    entity=group[0].entity,
                    period=group[0].period.isoformat(),
                    segment=group[0].segment,
                    key="|".join(key_values),
                    observed_a=amount,
                    observed_b=amount,
                    expected=amount,
                    actual=amount,
                    difference=amount,
                    materiality_threshold=rule.materiality_threshold,
                    severity=rule.severity,
                    evidence_record_ids=tuple(record.record_id for record in group),
                    signals=signals,
                    source_a=source,
                    source_b=source,
                    attributes={"duplicate_count": len(group)},
                )
            )
        return findings

    def _run_threshold(self, records: tuple[SourceRecord, ...], rule: VerificationRule) -> list[VerificationFinding]:
        source = rule.source
        source_records = self._filter_source(records, source or "")
        threshold = rule.threshold or Decimal("0")
        findings: list[VerificationFinding] = []
        groups = group_records_by(source_records, ())
        grouped = {}
        for record in source_records:
            key = self.matcher.key(record, rule.key_fields)
            grouped.setdefault(key, []).append(record)
        for key, group in grouped.items():
            amount = sum((record.amount for record in group), Decimal("0"))
            if amount <= threshold:
                continue
            signals = self._signals(group)
            findings.append(
                self._finding(
                    rule=rule,
                    kind="threshold_breach",
                    entity=group[0].entity,
                    period=group[0].period.isoformat(),
                    segment=group[0].segment,
                    key="|".join(key),
                    observed_a=amount,
                    observed_b=threshold,
                    expected=threshold,
                    actual=amount,
                    difference=amount - threshold,
                    materiality_threshold=rule.materiality_threshold,
                    severity=rule.severity,
                    evidence_record_ids=tuple(record.record_id for record in group),
                    signals=signals,
                    source_a=source,
                    source_b=None,
                    attributes={"threshold": str(threshold)},
                )
            )
        return findings

    def _pairwise_finding(
        self, rule: VerificationRule, outcome: MatchOutcome, total_records: int
    ) -> VerificationFinding:
        all_records = outcome.a_records + outcome.b_records
        signals = self._signals(all_records)
        if outcome.missing_side is not None:
            kind = "missing_source"
        elif not outcome.matched:
            kind = "amount_mismatch"
        else:
            kind = "matched"
        observed_a = outcome.expected
        observed_b = outcome.actual
        reference = all_records[0] if all_records else (outcome.a_records or outcome.b_records)[0]
        difference = outcome.difference
        severity = self._severity(rule.severity, difference, rule.materiality_threshold)
        return self._finding(
            rule=rule,
            kind=kind,
            entity=reference.entity,
            period=reference.period.isoformat(),
            segment=reference.segment,
            key="|".join(outcome.key),
            observed_a=observed_a,
            observed_b=observed_b,
            expected=observed_a,
            actual=observed_b,
            difference=difference,
            materiality_threshold=rule.materiality_threshold,
            severity=severity,
            evidence_record_ids=tuple(record.record_id for record in all_records),
            signals=signals,
            source_a=rule.source_a,
            source_b=rule.source_b,
            attributes={"total_source_records": total_records},
        )

    def _finding(
        self,
        rule: VerificationRule,
        kind: str,
        entity: str,
        period: str,
        segment: str,
        key: str,
        observed_a: Decimal,
        observed_b: Decimal,
        expected: Decimal,
        actual: Decimal,
        difference: Decimal,
        materiality_threshold: Decimal,
        severity: str,
        evidence_record_ids: tuple[str, ...],
        signals: tuple[str, ...],
        source_a: str | None,
        source_b: str | None,
        attributes: Mapping[str, Any] | None = None,
    ) -> VerificationFinding:
        material = abs(difference) >= materiality_threshold
        effective_severity = severity if material else "low"
        risk_score = self.SEVERITY_BASE.get(effective_severity, Decimal("0.30"))
        if not material:
            risk_score *= Decimal("0.40")
        finding_id = f"{rule.rule_id}:{key}:{kind}:{period}"
        return VerificationFinding(
            finding_id=finding_id,
            rule_id=rule.rule_id,
            rule_name=rule.name,
            metric=rule.metric,
            kind=kind,
            entity=entity,
            period=period,
            segment=segment,
            key=key,
            observed_a=observed_a,
            observed_b=observed_b,
            expected=expected,
            actual=actual,
            difference=difference,
            materiality_threshold=materiality_threshold,
            is_material=material,
            severity=effective_severity,
            risk_score=risk_score,
            evidence_record_ids=evidence_record_ids,
            evidence_signals=signals,
            source_a=source_a,
            source_b=source_b,
            attributes=dict(attributes or {}),
        )

    @staticmethod
    def _filter_source(records: tuple[SourceRecord, ...], source_name: str) -> tuple[SourceRecord, ...]:
        return tuple(record for record in records if record.source_name == source_name)

    @staticmethod
    def _signals(records: Iterable[SourceRecord]) -> tuple[str, ...]:
        seen: list[str] = []
        for record in records:
            signal = record.attributes.get("evidence_signal")
            if signal and signal not in seen:
                seen.append(signal)
        return tuple(seen)

    @staticmethod
    def _severity(config_severity: str, difference: Decimal, materiality: Decimal) -> str:
        return config_severity if abs(difference) >= materiality else "low"

