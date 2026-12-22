from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any, Iterable, Mapping

from eastfin.benchmark.evaluate import EXPECTED_ORDER, evaluate_benchmark
from eastfin.demo import restore_cases_from_payload, run_demo, write_json
from eastfin.evidence import (
    OcrEvidenceExtractor,
    OcrUnavailableError,
    PdfEvidenceExtractor,
)
from eastfin.evidence._pdf import make_simple_pdf
from eastfin.evidence.pdf import EXPECTED_FIELDS
from eastfin.evals.records import EvalPoint, EvalStatus, EvalSummary
from eastfin.evals.recorder import EvalRecorder
from eastfin.hardening import run_hardening
from eastfin.model.cases import CaseLifecycle, CaseStatus


DEFAULT_EVAL_RECORDS_TEMPLATE = (
    "artifacts/offline-evals/run-{seed}/eval-records.jsonl"
)
DEFAULT_IM_ALERTS_TEMPLATE = (
    "artifacts/offline-evals/run-{seed}/im/alerts.jsonl"
)


def run_offline_evals(
    seed: int = 20261221,
    data_dir: str | Path | None = None,
    keep_data: bool = False,
    eval_records_path: str | Path | None = None,
    im_alerts_path: str | Path | None = None,
    out_path: str | Path | None = None,
    metric_config_path: str | Path | None = None,
) -> dict[str, Any]:
    if im_alerts_path is None:
        im_alerts_path = DEFAULT_IM_ALERTS_TEMPLATE.replace(
            "{seed}", str(seed)
        )
    im_path = Path(im_alerts_path)
    im_path.parent.mkdir(parents=True, exist_ok=True)
    if not im_path.exists():
        im_path.write_text("", encoding="utf-8")
    payload = run_hardening(
        seed=seed,
        data_dir=data_dir,
        keep_data=keep_data,
        im_alerts_path=im_alerts_path,
        metric_config_path=metric_config_path,
    )

    points = _points(payload)
    run_id = f"offline-evals-{seed}"
    records_path = _records_path(eval_records_path, seed)
    recorder = EvalRecorder(records_path)
    for point in points:
        recorder.record(
            run_id=run_id,
            kind="eval_point",
            scope=point.key,
            payload=point.to_dict(),
        )
    recorder.record(
        run_id=run_id,
        kind="eval_run",
        scope="summary",
        payload={
            "summary": EvalSummary.from_points(points).to_dict(),
            "run": payload["run"],
            "calibration": payload["calibration"],
        },
    )

    result = {
        "schema_version": "1.0",
        "kind": "offline_evals",
        "run_id": run_id,
        "seed": seed,
        "points": [point.to_dict() for point in points],
        "summary": EvalSummary.from_points(points).to_dict(),
        "records_path": str(records_path),
        "im_alerts_path": str(im_alerts_path),
    }
    if out_path:
        write_json(result, out_path)
    return result


def _points(payload: dict[str, Any]) -> list[EvalPoint]:
    return [
        _doctor_point(),
        _benchmark_point(payload),
        _calibration_point(payload),
        _audit_point(payload),
        _replay_point(payload),
        _routing_point(payload),
        _approval_point(payload),
        _evidence_pdf_point(),
        _evidence_ocr_point(),
    ]


def _doctor_point() -> EvalPoint:
    from eastfin.demo import default_rules

    rules = default_rules()
    ok = bool(rules) and all(rule.enabled for rule in rules)
    return EvalPoint(
        key="doctor",
        label="Readiness doctor",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=f"rules_loaded={len(rules)}",
    )


def _benchmark_point(payload: dict[str, Any]) -> EvalPoint:
    expected = {
        anomaly["expected_root_cause"] for anomaly in payload.get("anomalies", [])
    }
    evaluation = evaluate_benchmark(payload)
    ok = (
        len(expected) >= len(EXPECTED_ORDER)
        and evaluation["overall"]["go_no_go"] == "go"
    )
    return EvalPoint(
        key="benchmark",
        label="Six-class benchmark gate",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=(
            f"seeded={len(expected)} precision="
            f"{evaluation['overall']['precision']} recall="
            f"{evaluation['overall']['recall']}"
        ),
    )


def _calibration_point(payload: dict[str, Any]) -> EvalPoint:
    calibration = payload.get("calibration", {})
    ok = calibration.get("recommended_go_no_go") == "go"
    return EvalPoint(
        key="calibration",
        label="Confidence calibration",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=(
            f"threshold={calibration.get('recommended_threshold')} "
            f"go={calibration.get('recommended_go_no_go')}"
        ),
    )


def _audit_point(payload: dict[str, Any]) -> EvalPoint:
    calibration = payload.get("calibration", {})
    ok = bool(payload.get("run", {}).get("audit_integrity")) and bool(
        calibration.get("audit_integrity")
    )
    return EvalPoint(
        key="audit",
        label="Audit chain integrity",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=(
            f"run={payload.get('run', {}).get('audit_integrity')} "
            f"calibration={calibration.get('audit_integrity')}"
        ),
    )


def _replay_point(payload: dict[str, Any]) -> EvalPoint:
    run = payload.get("run", {})
    ok = bool(run.get("deterministic_replay")) and bool(run.get("audit_integrity"))
    return EvalPoint(
        key="replay",
        label="Deterministic replay",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=f"replay={run.get('deterministic_replay')} audit={run.get('audit_integrity')}",
    )


def _routing_point(payload: dict[str, Any]) -> EvalPoint:
    routing = payload.get("routing", [])
    im_alert = sum(1 for decision in routing if decision.get("im_alert"))
    ok = len(routing) >= 6 and im_alert > 0
    return EvalPoint(
        key="routing",
        label="Risk routing and IM alerts",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=f"routed={len(routing)} im_alerts={im_alert}",
    )


def _approval_point(payload: dict[str, Any]) -> EvalPoint:
    cases = restore_cases_from_payload(payload)
    ok, detail = _approval_proof(cases)
    return EvalPoint(
        key="approval",
        label="Approval segregation",
        status=EvalStatus.PASS if ok else EvalStatus.FAIL,
        detail=detail,
    )


def _evidence_pdf_point() -> EvalPoint:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "evidence.pdf"
        path.write_bytes(make_simple_pdf(_evidence_lines()))
        attachment = PdfEvidenceExtractor().extract(path)
        ok = (
            not attachment.uncertain_fields
            and set(attachment.extracted_fields).issuperset(set(EXPECTED_FIELDS))
        )
        return EvalPoint(
            key="evidence_pdf",
            label="PDF text evidence extraction",
            status=EvalStatus.PASS if ok else EvalStatus.FAIL,
            detail=f"fields={len(attachment.extracted_fields)}",
        )


def _evidence_ocr_point() -> EvalPoint:
    try:
        OcrEvidenceExtractor().extract(Path("scan.png"))
    except OcrUnavailableError as error:
        return EvalPoint(
            key="evidence_ocr",
            label="OCR evidence extraction",
            status=EvalStatus.UNAVAILABLE,
            detail=str(error),
            required=False,
        )
    except Exception as error:
        return EvalPoint(
            key="evidence_ocr",
            label="OCR evidence extraction",
            status=EvalStatus.FAIL,
            detail=f"unexpected error: {error}",
        )
    return EvalPoint(
        key="evidence_ocr",
        label="OCR evidence extraction",
        status=EvalStatus.PASS,
        detail="OCR engine returned an attachment",
    )


def _approval_proof(cases: Iterable[Any]) -> tuple[bool, str]:
    target = next((case for case in cases if case.high_risk), None)
    if target is None:
        return False, "no high-risk case selected"
    steps = (
        (CaseStatus.INVESTIGATING, "investigator"),
        (CaseStatus.PROPOSED, "investigator"),
        (CaseStatus.REVIEWED, "reviewer"),
        (CaseStatus.APPROVED, "approver"),
        (CaseStatus.ACTIONED, "approver"),
        (CaseStatus.ARCHIVED, "approver"),
    )
    try:
        for status, role in steps:
            CaseLifecycle.transition(target, status, role)
    except Exception as error:
        return False, str(error)
    ok = (
        target.status == CaseStatus.ARCHIVED
        and target.reviewed_by == "reviewer"
        and target.approved_by == "approver"
        and target.reviewed_by != target.approved_by
    )
    return ok, (
        f"status={target.status.value} reviewed_by={target.reviewed_by} "
        f"approved_by={target.approved_by}"
    )


def _evidence_lines() -> list[str]:
    return [
        "record_id: R1",
        "source_name: erp_general_ledger",
        "entity: POWERCO_NORTH",
        "period: 2026-12-01",
        "segment: power",
        "document_id: GLDOC-1",
        "counterparty: CLIENT1",
        "amount: 1000",
        "currency: CNY",
        "posting_date: 2026-12-01",
        "status: posted",
        "evidence_signal: ",
    ]


def _records_path(path: str | Path | None, seed: int) -> Path:
    if path:
        return Path(str(path).replace("{seed}", str(seed)))
    return Path(DEFAULT_EVAL_RECORDS_TEMPLATE.replace("{seed}", str(seed)))
