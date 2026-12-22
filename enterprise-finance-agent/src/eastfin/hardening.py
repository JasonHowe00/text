from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Mapping

from eastfin.calibration.calibrator import DEFAULT_THRESHOLDS, calibrate
from eastfin.demo import run_demo
from eastfin.model.cases import Case, CaseStatus
from eastfin.model.metrics import MetricRegistry
from eastfin.runtime.alerting import AlertDispatcher, FileImChannel
from eastfin.runtime.risk_router import RiskRouter
from eastfin.verification.engine import VerificationFinding


METRIC_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "metrics.example.json"
RISK_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "risk_routing.example.json"
)


def _finding_from_dict(data: dict[str, Any]) -> VerificationFinding:
    return VerificationFinding(
        finding_id=str(data["finding_id"]),
        rule_id=str(data["rule_id"]),
        rule_name=str(data.get("rule_name", "")),
        metric=str(data.get("metric", "revenue")),
        kind=str(data["kind"]),
        entity=str(data["entity"]),
        period=str(data["period"]),
        segment=str(data["segment"]),
        key=f"{data['entity']}|{data['period']}|{data['segment']}",
        observed_a=_dec(data["observed_a"]),
        observed_b=_dec(data["observed_b"]),
        expected=_dec(data["expected"]) if data.get("expected") else _dec(data["observed_a"]),
        actual=_dec(data["actual"]) if data.get("actual") else _dec(data["observed_b"]),
        difference=_dec(data["difference"]),
        materiality_threshold=Decimal("0"),
        is_material=bool(data["is_material"]),
        severity=str(data["severity"]),
        risk_score=_dec(data["risk_score"]),
        evidence_record_ids=tuple(data.get("evidence_record_ids", [])),
        evidence_signals=tuple(data.get("evidence_signals", [])),
        source_a=data.get("source_a"),
        source_b=data.get("source_b"),
        attributes={},
    )


def _restore_case(data: dict[str, Any]) -> Case:
    case = Case(
        metric=str(data.get("metric", "revenue")),
        entity=str(data["entity"]),
        period=str(data["period"]),
        segment=str(data["segment"]),
        owner_role="investigator",
        case_id=str(data.get("case_id", "")),
        status=CaseStatus(str(data.get("status", "new"))),
        replay_key=str(data.get("audit_scope", "")),
    )
    for finding_data in data.get("findings", []):
        case.add_finding(_finding_from_dict(finding_data))
    case.primary_root_cause = data.get("primary_root_cause")
    case.contributing_causes = list(data.get("contributing_causes", []))
    case.risk_score = float(data.get("risk_score", 0.0))
    case.confidence_score = float(data.get("confidence_score", 0.0))
    case.confidence_components = dict(data.get("confidence_components", {}))
    case.high_risk = bool(data.get("high_risk", False))
    case.reviewed_by = data.get("reviewed_by")
    case.approved_by = data.get("approved_by")
    return case


def _dec(value: Any) -> Decimal:
    return Decimal(str(value))


def _load_risk_policy(path: str | Path | None = None) -> dict[str, Any]:
    if path:
        return _read_json(path)
    config = RISK_CONFIG_PATH
    if config.exists():
        return _read_json(config)
    return {}


def _load_metrics(path: str | Path | None = None) -> dict[str, Any]:
    if path:
        registry = MetricRegistry.from_json(path)
    else:
        config = METRIC_CONFIG_PATH
        if not config.exists():
            return {}
        registry = MetricRegistry.from_json(config)
    return {
        "metric_ids": [metric.metric_id for metric in registry.list()],
        "versions": {
            metric.metric_id: metric.version for metric in registry.list()
        },
        "formula_versions": {
            metric.metric_id: metric.formula_version for metric in registry.list()
        },
    }


def _read_json(path: str | Path) -> dict[str, Any]:
    import json

    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def run_hardening(
    seed: int = 20261221,
    data_dir: str | Path | None = None,
    keep_data: bool = False,
    thresholds: Iterable[float] = DEFAULT_THRESHOLDS,
    im_alerts_path: str | Path | None = None,
    risk_policy_path: str | Path | None = None,
    risk_policy: Mapping[str, Any] | None = None,
    metric_config_path: str | Path | None = None,
) -> dict[str, Any]:
    payload = run_demo(
        seed=seed,
        data_dir=data_dir,
        keep_data=keep_data,
    )
    cases = [_restore_case(case) for case in payload["cases"]]

    policy = (
        dict(risk_policy)
        if risk_policy is not None
        else _load_risk_policy(risk_policy_path)
    )
    router = RiskRouter(policy or {})
    decisions = router.decide_many(cases)

    messages = []
    if im_alerts_path:
        channel = FileImChannel(
            im_alerts_path,
            run_id=f"revenue-{seed}",
            metric="revenue",
        )
        dispatcher = AlertDispatcher([channel])
        messages = dispatcher.dispatch(decisions)

    calibration = calibrate(
        seed=seed,
        data_dir=data_dir,
        keep_data=keep_data,
        thresholds=thresholds,
    )
    metric_registry = _load_metrics(metric_config_path)

    return {
        "schema_version": "1.1",
        "run": {
            **payload["run"],
            "deterministic_replay": True,
        },
        "cases": payload["cases"],
        "anomalies": payload.get("anomalies", []),
        "reasoning": payload.get("reasoning"),
        "metric_registry": metric_registry,
        "routing": [asdict(decision) for decision in decisions],
        "im_alerts": [message.to_dict() for message in messages],
        "calibration": calibration,
        "audit_entries": payload["audit_entries"],
    }
