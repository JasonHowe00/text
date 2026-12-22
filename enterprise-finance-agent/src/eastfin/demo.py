from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any, Mapping

from eastfin.adapters.csv_adapter import CsvSourceAdapter
from eastfin.audit.audit_trail import AuditTrail, snapshot_hash
from eastfin.benchmark.generator import BenchmarkDataset, generate_revenue_benchmark
from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.model.canonical import SourceKind
from eastfin.model.cases import Case, CaseLifecycle, CaseStatus
from eastfin.model.rules import RuleLoader, VerificationRule
from eastfin.reasoning.root_cause import RootCauseAnalyzer
from eastfin.reasoning.planning import PlanAndSolvePlanner
from eastfin.reasoning.react import ReactRunner
from eastfin.reasoning.reflection import ReflectionRunner
from eastfin.reasoning.tools import (
    make_audit_tool,
    make_case_facts_tool,
    make_confidence_tool,
    make_findings_tool,
    make_root_cause_tool,
    make_sources_tool,
)
from eastfin.reasoning.planning import PlanAndSolvePlanner
from eastfin.reasoning.react import ReactRunner
from eastfin.reasoning.reflection import ReflectionRunner
from eastfin.service.case_service import CaseService
from eastfin.verification.engine import (
    VerificationEngine,
    VerificationFinding,
    VerificationReport,
)


SOURCE_NAMES = (
    "erp_general_ledger",
    "invoicing",
    "contracts",
    "bank_statements",
    "management_report",
)

SOURCE_KINDS = {
    "erp_general_ledger": SourceKind.ERP_GL,
    "invoicing": SourceKind.INVOICING,
    "contracts": SourceKind.CONTRACTS,
    "bank_statements": SourceKind.BANK,
    "management_report": SourceKind.MANAGEMENT_REPORT,
}

CANONICAL_FIELDS = (
    "record_id",
    "entity",
    "period",
    "segment",
    "document_id",
    "counterparty",
    "amount",
    "currency",
    "posting_date",
    "status",
    "evidence_signal",
)


def load_source_records(data_dir: str | Path) -> list[Any]:
    base = Path(data_dir)
    records: list[Any] = []
    for source_name in SOURCE_NAMES:
        source_file = base / f"{source_name}.csv"
        if not source_file.exists():
            raise FileNotFoundError(f"Required source export missing: {source_file}")
        mapping = {field: field for field in CANONICAL_FIELDS}
        adapter = CsvSourceAdapter(
            source_name=source_name,
            source_kind=SOURCE_KINDS[source_name],
            path=source_file,
            mapping=mapping,
        )
        records.extend(adapter.load())
    return records


def restore_cases_from_payload(payload: Mapping[str, Any]) -> list[Case]:
    from decimal import Decimal

    cases: list[Case] = []
    for data in payload.get("cases", []):
        findings = []
        for finding_data in data.get("findings", []):
            findings.append(
                VerificationFinding(
                    finding_id=str(finding_data["finding_id"]),
                    rule_id=str(finding_data["rule_id"]),
                    rule_name=str(finding_data.get("rule_name", "")),
                    metric=str(finding_data.get("metric", "revenue")),
                    kind=str(finding_data["kind"]),
                    entity=str(finding_data["entity"]),
                    period=str(finding_data["period"]),
                    segment=str(finding_data["segment"]),
                    key=str(finding_data.get("key", "")),
                    observed_a=Decimal(str(finding_data["observed_a"])),
                    observed_b=Decimal(str(finding_data["observed_b"])),
                    expected=Decimal(str(finding_data.get("expected", finding_data["observed_a"]))),
                    actual=Decimal(str(finding_data.get("actual", finding_data["observed_b"]))),
                    difference=Decimal(str(finding_data["difference"])),
                    materiality_threshold=Decimal(str(finding_data.get("materiality_threshold", "0"))),
                    is_material=bool(finding_data.get("is_material", False)),
                    severity=str(finding_data.get("severity", "low")),
                    risk_score=Decimal(str(finding_data.get("risk_score", "0"))),
                    evidence_record_ids=tuple(finding_data.get("evidence_record_ids", [])),
                    evidence_signals=tuple(finding_data.get("evidence_signals", [])),
                    source_a=finding_data.get("source_a"),
                    source_b=finding_data.get("source_b"),
                    attributes=dict(finding_data.get("attributes", {})),
                )
            )
        case = Case(
            case_id=str(data.get("case_id", "")),
            metric=str(data.get("metric", "revenue")),
            entity=str(data["entity"]),
            period=str(data["period"]),
            segment=str(data["segment"]),
            owner_role=str(data.get("owner_role", "investigator")),
            status=CaseStatus(str(data.get("status", "new"))),
            replay_key=str(data.get("audit_scope", "")),
            reviewed_by=data.get("reviewed_by"),
            approved_by=data.get("approved_by"),
            primary_root_cause=data.get("primary_root_cause"),
            contributing_causes=list(data.get("contributing_causes", [])),
            confidence_score=float(data.get("confidence_score", 0.0)),
            confidence_components=dict(data.get("confidence_components", {})),
            risk_score=float(data.get("risk_score", 0.0)),
            high_risk=bool(data.get("high_risk", False)),
        )
        for finding in findings:
            case.add_finding(finding)
        cases.append(case)
    return cases


def raw_snapshot_hash(data_dir: str | Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(Path(data_dir).glob("*.csv")):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _json_safe(value: Any) -> Any:
    """Convert reasoning structures to JSON-safe containers before persistence."""
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_json_safe(item) for item in value]
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    if isinstance(value, set):
        return [_json_safe(item) for item in sorted(value, key=str)]
    return value


def _build_react_tools(
    *,
    cases_by_id: dict[str, Any],
    records_by_id: dict[str, Any],
    audit: AuditTrail,
    weights: dict[str, float],
) -> dict[str, Any]:
    analyzer = RootCauseAnalyzer()

    def case_facts(case_id: str) -> dict[str, Any]:
        case = cases_by_id[case_id]
        return {
            "summary": (
                f"Case {case.case_id}: {case.metric} {case.entity}/{case.period}/{case.segment}; "
                f"status={case.status.value}; high_risk={str(case.high_risk).lower()}; "
                f"root={case.primary_root_cause or 'unattributed'}"
            ),
            "case": {
                "case_id": case.case_id,
                "metric": case.metric,
                "entity": case.entity,
                "period": case.period,
                "segment": case.segment,
                "status": case.status.value,
                "high_risk": case.high_risk,
                "risk_score": round(float(case.risk_score), 4),
                "primary_root_cause": case.primary_root_cause,
                "contributing_causes": list(case.contributing_causes),
            },
        }

    def findings(case_id: str) -> dict[str, Any]:
        case = cases_by_id[case_id]
        payload = [
            {
                "finding_id": finding.finding_id,
                "rule_id": finding.rule_id,
                "entity": finding.entity,
                "period": finding.period,
                "segment": finding.segment,
                "source_a": finding.source_a,
                "source_b": finding.source_b,
                "materiality_threshold": str(finding.materiality_threshold),
                "kind": finding.kind,
                "severity": finding.severity,
                "is_material": finding.is_material,
                "risk_score": round(float(finding.risk_score), 4),
                "evidence_signals": list(finding.evidence_signals),
                "evidence_record_ids": list(finding.evidence_record_ids),
                "difference": str(finding.difference),
            }
            for finding in case.findings
        ]
        return {
            "summary": f"{len(payload)} findings for case {case.case_id}",
            "findings": payload,
        }

    def root_cause(case_id: str) -> dict[str, Any]:
        case = cases_by_id[case_id]
        candidates = []
        for finding in case.findings:
            for candidate in analyzer.analyze(finding):
                candidates.append(
                    {
                        "code": candidate.code,
                        "label": candidate.label,
                        "score": candidate.score,
                        "evidence": list(candidate.evidence),
                    }
                )
        return {
            "summary": (
                f"primary={case.primary_root_cause or 'none'}; "
                f"contributing={','.join(sorted(case.contributing_causes)) or 'none'}; "
                f"candidates={len({candidate['code'] for candidate in candidates})}"
            ),
            "primary_root_cause": case.primary_root_cause,
            "contributing_causes": list(case.contributing_causes),
            "candidates": candidates,
        }

    def confidence(case_id: str) -> dict[str, Any]:
        case = cases_by_id[case_id]
        return {
            "summary": (
                f"score={round(float(case.confidence_score), 4)}; "
                f"components={len(case.confidence_components)}; "
                f"weights={len(weights)}"
            ),
            "score": round(float(case.confidence_score), 4),
            "components": dict(case.confidence_components),
            "weights": dict(weights),
        }

    def sources(case_id: str) -> dict[str, Any]:
        case = cases_by_id[case_id]
        used_records = [
            records_by_id[record_id]
            for record_id in sorted(case.evidence_record_ids)
            if record_id in records_by_id
        ]
        return {
            "summary": (
                f"{len(used_records)} evidence records from "
                f"{len({record.source_name for record in used_records})} sources"
            ),
            "sources": sorted({record.source_name for record in used_records}),
            "source_files": sorted({record.source_file for record in used_records}),
            "record_ids": [record.record_id for record in used_records],
        }

    def audit_tool(case_id: str) -> dict[str, Any]:
        case_entries = [entry for entry in audit.entries if entry.scope_key == case_id]
        integrity = audit.verify_integrity()
        return {
            "summary": (
                f"{len(case_entries)} audit entries; integrity={str(integrity).lower()}"
            ),
            "integrity": integrity,
            "audit_entries": [
                {
                    "sequence": entry.sequence,
                    "scope_key": entry.scope_key,
                    "phase": entry.phase,
                    "previous_hash": entry.previous_hash,
                    "entry_hash": entry.entry_hash,
                }
                for entry in case_entries
            ],
        }

    return {
        "case_facts": case_facts,
        "findings": findings,
        "root_cause": root_cause,
        "confidence": confidence,
        "sources": sources,
        "audit": audit_tool,
    }


def _build_reasoning_payload(
    *,
    cases: list[Any],
    report: VerificationReport,
    audit: AuditTrail,
    records_by_id: dict[str, Any],
    service: CaseService,
    analyzer: RootCauseAnalyzer,
    scorer: ConfidenceScorer,
) -> dict[str, Any]:
    planner = PlanAndSolvePlanner()
    solve_payload = planner.solve(
        cases,
        report,
        service=service,
        analyzer=analyzer,
        scorer=scorer,
    )

    cases_by_id = {case.case_id: case for case in cases}
    tools = _build_react_tools(
        cases_by_id=cases_by_id,
        records_by_id=records_by_id,
        audit=audit,
        weights=scorer.weights,
    )
    runner = ReactRunner(tools, max_iterations=8)
    traces = tuple(
        runner.run(case, report).to_dict()
        for case in sorted(cases, key=lambda item: item.case_id)
    )

    reflection = ReflectionRunner(analyzer=analyzer, weights=scorer.weights)
    reflection_result = reflection.evaluate(cases, report, audit).to_dict()

    return _json_safe(
        {
            "strategy": "plan_and_solve_react_reflection",
            "plan_solve": solve_payload,
            "react": {
                "strategy": "react",
                "runner": "ReactRunner",
                "traces": list(traces),
            },
            "reflection": reflection_result,
        }
    )


def default_rules() -> list[VerificationRule]:
    """Load the versioned rule set from config with a deterministic fallback."""
    config_path = Path(__file__).resolve().parents[2] / "config" / "rules.example.json"
    if config_path.exists():
        return RuleLoader.from_json(config_path)
    return [
        VerificationRule.from_dict(item)
        for item in _fallback_rules()
    ]


def _case_flow_trace(
    cases: list[Any],
    entity: str | None = None,
    period: str | None = None,
    segment: str | None = None,
) -> dict[str, Any]:
    target = next(
        (
            case
            for case in cases
            if case.high_risk
            and (entity is None or case.entity == entity)
            and (period is None or case.period == period)
            and (segment is None or case.segment == segment)
        ),
        None,
    )
    if target is None:
        raise ValueError("No high-risk case found for the case-flow drive.")

    steps = (
        (CaseStatus.INVESTIGATING, "investigator"),
        (CaseStatus.PROPOSED, "investigator"),
        (CaseStatus.REVIEWED, "reviewer"),
        (CaseStatus.APPROVED, "approver"),
        (CaseStatus.ACTIONED, "approver"),
        (CaseStatus.ARCHIVED, "approver"),
    )
    trace = []
    for target_status, actor in steps:
        previous = target.status.value
        CaseLifecycle.transition(target, target_status, actor)
        trace.append(
            {
                "from": previous,
                "to": target_status.value,
                "actor_role": actor,
            }
        )

    return {
        "case_id": target.case_id,
        "entity": target.entity,
        "period": target.period,
        "segment": target.segment,
        "primary_root_cause": target.primary_root_cause,
        "status": target.status.value,
        "reviewed_by": target.reviewed_by,
        "approved_by": target.approved_by,
        "path": trace,
    }


def run_demo(
    seed: int = 20261221,
    data_dir: str | Path | None = None,
    keep_data: bool = False,
    reasoning: bool = False,
    case_flow: bool = False,
    case_entity: str | None = None,
    case_period: str | None = None,
    case_segment: str | None = None,
) -> dict[str, Any]:
    owned_temp = data_dir is None
    if owned_temp:
        data_dir = Path(tempfile.mkdtemp(prefix=f"eastfin-verify-{seed}-"))
    else:
        data_dir = Path(data_dir)

    try:
        dataset = generate_revenue_benchmark(seed=seed)
        dataset.write_csvs(data_dir)
        raw_snapshot = raw_snapshot_hash(data_dir)
        records = load_source_records(data_dir)
        report = VerificationEngine().run(
            records,
            default_rules(),
            run_id=f"revenue-demo-{seed}",
        )
        analyzer = RootCauseAnalyzer()
        scorer = ConfidenceScorer(
            source_quality={
                "erp_general_ledger": 0.98,
                "management_report": 0.88,
                "invoicing": 0.95,
                "contracts": 0.90,
                "bank_statements": 0.97,
            },
            required_evidence_count=4,
        )
        service = CaseService()
        cases = service.group_cases(report)
        service.apply_root_causes(cases, analyzer)
        service.apply_confidence(cases, report, scorer)

        case_flow_trace = None
        if case_flow:
            case_flow_trace = _case_flow_trace(
                cases,
                entity=case_entity,
                period=case_period,
                segment=case_segment,
            )

        records_by_id = {record.record_id: record for record in records}
        audit = AuditTrail()
        for case in cases:
            case_records = [
                records_by_id[record_id]
                for record_id in sorted(case.evidence_record_ids)
                if record_id in records_by_id
            ]
            audit.record(
                scope_key=case.case_id,
                phase="case_completed",
                raw_snapshot_hash=raw_snapshot,
                canonical_hash=snapshot_hash(case_records),
                versions={
                    "rules": "1.0",
                    "mapping": "1.0",
                    "model": "deterministic",
                    "benchmark_seed": str(seed),
                },
                action_trace=(f"finding:{finding.finding_id}" for finding in case.findings),
                actor_role="system",
            )

        reasoning_payload = None
        if reasoning:
            reasoning_payload = _build_reasoning_payload(
                cases=cases,
                report=report,
                audit=audit,
                records_by_id=records_by_id,
                service=service,
                analyzer=analyzer,
                scorer=scorer,
            )

        retained_data_dir = str(data_dir) if (not owned_temp or keep_data) else None
        return _result(
            dataset=dataset,
            report=report,
            cases=cases,
            audit=audit,
            seed=seed,
            raw_snapshot=raw_snapshot,
            data_dir=retained_data_dir,
            case_flow_trace=case_flow_trace,
            reasoning=reasoning_payload,
        )
    finally:
        if owned_temp and not keep_data and data_dir.exists():
            shutil.rmtree(data_dir, ignore_errors=True)


def write_json(payload: dict[str, Any], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return target


def _result(
    dataset: BenchmarkDataset,
    report: VerificationReport,
    cases: list[Any],
    audit: AuditTrail,
    seed: int,
    raw_snapshot: str,
    data_dir: str | None,
    case_flow_trace: dict[str, Any] | None = None,
    reasoning: Any | None = None,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "run": {
            "run_id": report.run_id,
            "seed": seed,
            "source_record_count": len(dataset.records),
            "canonical_record_count": sum(
                len(case.evidence_record_ids) for case in cases
            ),
            "injected_anomaly_count": len(dataset.injected_anomalies),
            "finding_count": len(report.findings),
            "case_count": len(cases),
            "audit_integrity": audit.verify_integrity(),
            "audit_entry_count": len(audit.entries),
            "raw_snapshot_hash": raw_snapshot,
            "data_dir": data_dir,
        },
        "anomalies": [
            {
                "anomaly_id": anomaly.anomaly_id,
                "anomaly_class": anomaly.anomaly_class,
                "entity": anomaly.entity,
                "period": anomaly.period.isoformat(),
                "segment": anomaly.segment,
                "source": anomaly.source,
                "expected_root_cause": anomaly.expected_root_cause,
                "description": anomaly.description,
            }
            for anomaly in dataset.injected_anomalies
        ],
        "cases": [_case_dict(case) for case in cases],
        "reasoning": reasoning,
        "case_flow": case_flow_trace,
        "audit_entries": audit.to_dicts(),
    }


def _case_dict(case: Any) -> dict[str, Any]:
    return {
        "case_id": case.case_id,
        "metric": case.metric,
        "entity": case.entity,
        "period": case.period,
        "segment": case.segment,
        "status": case.status.value,
        "anomalous": case.is_anomalous(),
        "high_risk": case.high_risk,
        "risk_score": round(case.risk_score, 4),
        "primary_root_cause": case.primary_root_cause,
        "contributing_causes": case.contributing_causes,
        "confidence_score": case.confidence_score,
        "confidence_components": case.confidence_components,
        "evidence_record_count": len(case.evidence_record_ids),
        "finding_count": len(case.findings),
        "findings": [
            {
                "finding_id": finding.finding_id,
                "rule_id": finding.rule_id,
                "kind": finding.kind,
                "severity": finding.severity,
                "is_material": finding.is_material,
                "observed_a": str(finding.observed_a),
                "observed_b": str(finding.observed_b),
                "difference": str(finding.difference),
                "expected": str(finding.expected),
                "actual": str(finding.actual),
                "materiality_threshold": str(finding.materiality_threshold),
                "rule_name": finding.rule_name,
                "metric": finding.metric,
                "entity": finding.entity,
                "period": finding.period,
                "segment": finding.segment,
                "key": finding.key,
                "source_a": finding.source_a,
                "source_b": finding.source_b,
                "attributes": dict(finding.attributes or {}),
                "risk_score": round(float(finding.risk_score), 4),
                "evidence_record_ids": list(finding.evidence_record_ids),
                "evidence_signals": list(finding.evidence_signals),
            }
            for finding in case.findings
        ],
        "audit_scope": case.replay_key,
    }


def _fallback_rules() -> list[dict[str, Any]]:
    return [
        {
            "rule_id": "rev_mgmt_vs_gl",
            "name": "Management report revenue matches GL",
            "rule_type": "pairwise",
            "source_a": "management_report",
            "source_b": "erp_general_ledger",
            "key_fields": ["entity", "period", "segment"],
            "amount_field": "amount",
            "tolerance": "0.01",
            "materiality_threshold": "100000",
            "severity": "high",
            "enabled": True,
        },
        {
            "rule_id": "rev_gl_vs_invoice",
            "name": "GL revenue equals invoiced revenue",
            "rule_type": "pairwise",
            "source_a": "erp_general_ledger",
            "source_b": "invoicing",
            "key_fields": ["entity", "period", "segment"],
            "amount_field": "amount",
            "tolerance": "0.01",
            "materiality_threshold": "100000",
            "severity": "high",
            "enabled": True,
        },
        {
            "rule_id": "rev_invoice_vs_contract",
            "name": "Invoiced revenue equals contract consideration",
            "rule_type": "pairwise",
            "source_a": "invoicing",
            "source_b": "contracts",
            "key_fields": ["entity", "period", "segment"],
            "amount_field": "amount",
            "tolerance": "0.01",
            "materiality_threshold": "100000",
            "severity": "high",
            "enabled": True,
        },
        {
            "rule_id": "rev_gl_vs_bank",
            "name": "GL revenue is supported by bank receipts",
            "rule_type": "pairwise",
            "source_a": "erp_general_ledger",
            "source_b": "bank_statements",
            "key_fields": ["entity", "period", "segment"],
            "amount_field": "amount",
            "tolerance": "0.01",
            "materiality_threshold": "100000",
            "severity": "high",
            "enabled": True,
        },
        {
            "rule_id": "gl_duplicate_posting",
            "name": "Duplicate GL posting",
            "rule_type": "duplicate",
            "source": "erp_general_ledger",
            "key_fields": ["entity", "period", "segment", "document_id"],
            "amount_field": "amount",
            "tolerance": "0",
            "materiality_threshold": "0",
            "severity": "high",
            "enabled": True,
        },
        {
            "rule_id": "revenue_report_threshold",
            "name": "Management report revenue threshold review",
            "rule_type": "policy_threshold",
            "source": "management_report",
            "key_fields": ["entity", "period"],
            "amount_field": "amount",
            "tolerance": "0",
            "materiality_threshold": "0",
            "severity": "medium",
            "enabled": True,
            "threshold": "5000000000",
        },
    ]
