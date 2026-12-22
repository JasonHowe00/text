from __future__ import annotations

from datetime import date
from decimal import Decimal

from eastfin.model.canonical import SourceKind, SourceRecord
from eastfin.verification.engine import VerificationFinding


def make_record(
    record_id: str = "R1",
    source_name: str = "erp_general_ledger",
    source_kind: SourceKind = SourceKind.ERP_GL,
    entity: str = "POWERCO_NORTH",
    period: date = date(2026, 12, 1),
    segment: str = "power",
    document_id: str = "DOC1",
    amount: str = "1000",
    counterparty: str = "CLIENT1",
    attributes: dict[str, str] | None = None,
) -> SourceRecord:
    return SourceRecord(
        record_id=record_id,
        source_name=source_name,
        source_kind=source_kind,
        entity=entity,
        period=period,
        segment=segment,
        document_id=document_id,
        counterparty=counterparty,
        amount=Decimal(amount),
        currency="CNY",
        posting_date=period,
        status="posted",
        attributes=dict(attributes or {}),
        source_file=f"{source_name}.csv",
        row_number=1,
        mapping_version="1.0",
    )


def make_finding(
    rule_id: str = "rule1",
    kind: str = "amount_mismatch",
    entity: str = "POWERCO_NORTH",
    period: str = "2026-12-01",
    segment: str = "power",
    observed_a: str = "1000",
    observed_b: str = "900",
    severity: str = "high",
    risk_score: str = "0.9",
    evidence_record_ids: tuple[str, ...] = ("R1", "R2"),
    evidence_signals: tuple[str, ...] = (),
    source_a: str | None = "management_report",
    source_b: str | None = "erp_general_ledger",
) -> VerificationFinding:
    a = Decimal(observed_a)
    b = Decimal(observed_b)
    return VerificationFinding(
        finding_id=f"{rule_id}:{entity}:{period}:{segment}:{kind}",
        rule_id=rule_id,
        rule_name="Test rule",
        metric="revenue",
        kind=kind,
        entity=entity,
        period=period,
        segment=segment,
        key=f"{entity}|{period}|{segment}",
        observed_a=a,
        observed_b=b,
        expected=a,
        actual=b,
        difference=a - b,
        materiality_threshold=Decimal("0"),
        is_material=kind != "matched",
        severity=severity,
        risk_score=Decimal(risk_score),
        evidence_record_ids=evidence_record_ids,
        evidence_signals=evidence_signals,
        source_a=source_a,
        source_b=source_b,
    )
