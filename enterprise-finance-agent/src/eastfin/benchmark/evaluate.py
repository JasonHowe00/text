from __future__ import annotations

from typing import Any


EXPECTED_ORDER = (
    "duplicate_posting",
    "classification_error",
    "timing_difference",
    "invoice_contract_mismatch",
    "missing_incomplete_source",
    "revenue_overstatement",
)


def evaluate_benchmark(
    payload: dict[str, Any],
    confidence_threshold: float = 0.0,
) -> dict[str, Any]:
    predicted_primary = {
        case["primary_root_cause"]
        for case in payload.get("cases", [])
        if case.get("primary_root_cause")
        and case["confidence_score"] >= confidence_threshold
    }
    predicted_all = set(predicted_primary)
    for case in payload.get("cases", []):
        if case["confidence_score"] >= confidence_threshold:
            predicted_all.update(case.get("contributing_causes", []))

    expected = {
        anomaly["expected_root_cause"] for anomaly in payload.get("anomalies", [])
    }
    per_class = []
    for anomaly_class in EXPECTED_ORDER:
        recall = 1.0 if anomaly_class in predicted_all else 0.0
        precision = 1.0 if anomaly_class in predicted_primary else 0.0
        per_class.append(
            {
                "anomaly_class": anomaly_class,
                "expected": anomaly_class in expected,
                "precision": precision,
                "recall": recall,
            }
        )

    overall_precision = (
        sum(item["precision"] for item in per_class) / len(per_class)
        if per_class
        else 0.0
    )
    overall_recall = (
        sum(item["recall"] for item in per_class) / len(per_class)
        if per_class
        else 0.0
    )
    audit_integrity = bool(payload.get("run", {}).get("audit_integrity"))
    passed = (
        audit_integrity
        and len(expected) >= 6
        and overall_precision >= 1.0
        and overall_recall >= 1.0
    )
    return {
        "confidence_threshold": confidence_threshold,
        "audit_integrity": audit_integrity,
        "per_class": per_class,
        "overall": {
            "precision": round(overall_precision, 4),
            "recall": round(overall_recall, 4),
            "go_no_go": "go" if passed else "no-go",
        },
    }
