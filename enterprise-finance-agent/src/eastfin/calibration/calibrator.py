from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable

from eastfin.benchmark.evaluate import evaluate_benchmark
from eastfin.demo import run_demo


DEFAULT_THRESHOLDS = (
    0.0,
    0.1,
    0.2,
    0.3,
    0.4,
    0.5,
    0.6,
    0.7,
    0.8,
    0.9,
    1.0,
)


def calibrate(
    seed: int = 20261221,
    data_dir: str | Path | None = None,
    keep_data: bool = False,
    thresholds: Iterable[float] = DEFAULT_THRESHOLDS,
    metric_id: str = "revenue",
) -> dict[str, Any]:
    payload = run_demo(
        seed=seed,
        data_dir=data_dir,
        keep_data=keep_data,
    )
    rows = []
    for threshold in thresholds:
        threshold = round(float(threshold), 4)
        evaluation = evaluate_benchmark(
            payload,
            confidence_threshold=threshold,
        )
        detected = [
            item["anomaly_class"]
            for item in evaluation["per_class"]
            if item["recall"] == 1.0
        ]
        missed = [
            item["anomaly_class"]
            for item in evaluation["per_class"]
            if item["recall"] < 1.0
        ]
        rows.append(
            {
                "confidence_threshold": threshold,
                "precision": evaluation["overall"]["precision"],
                "recall": evaluation["overall"]["recall"],
                "audit_integrity": evaluation["audit_integrity"],
                "go_no_go": evaluation["overall"]["go_no_go"],
                "detected_classes": detected,
                "missed_classes": missed,
            }
        )
    best = max(
        rows,
        key=lambda row: (
            row["precision"] + row["recall"],
            -row["confidence_threshold"],
        ),
    )
    return {
        "metric_id": metric_id,
        "seed": seed,
        "audit_integrity": payload["run"]["audit_integrity"],
        "recommended_threshold": best["confidence_threshold"],
        "recommended_go_no_go": best["go_no_go"],
        "recommendation_reason": (
            "Chosen threshold maximizes precision plus recall and is the lowest "
            "threshold that achieves that combined score."
        ),
        "threshold_range": [
            min(rows, key=lambda row: row["confidence_threshold"])[
                "confidence_threshold"
            ],
            max(rows, key=lambda row: row["confidence_threshold"])[
                "confidence_threshold"
            ],
        ],
        "rows": rows,
    }
