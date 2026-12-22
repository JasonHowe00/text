# Run offline evals

Offline evals run the local verification stack through a set of deterministic evaluation points, write one JSONL record per point and run, and return a go/no-go summary that a controller can review without contacting any remote evaluation service.

## Sub-features

- `eval-doctor` checks package readiness and enabled rules.
- `eval-benchmark` checks all six seeded anomaly classes and per-class metrics.
- `eval-calibration` checks the recommended calibration threshold and go/no-go.
- `eval-audit` checks hash-chain audit integrity.
- `eval-replay` checks deterministic replay of the harden run.
- `eval-routing` checks case routing and IM alert coverage.
- `eval-approval` checks segregation of duties through the terminal approval flow.
- `eval-evidence-pdf` checks exact text-field extraction from a simple PDF attachment.
- `eval-evidence-ocr` is required `false` and reports unavailable until an OCR engine is authorized.
- `eval-records` appends every point and the run summary to a local JSONL records file.
- `eval-go-no-go` derives a local go/no-go decision from required evaluation points.

## How to get to it (user POV)

- Run `control-eastfin offline-evals --seed 20261221 --data-dir <data-dir> --keep-data --eval-records <records.jsonl> --im-alerts <alerts.jsonl> --out <offline-evals.json>` from the project root.
- Open `<offline-evals.json>` and read `summary`, `points`, `records_path`, and `im_alerts_path`.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- The retained harden artifact exists at `<seed>/harden.json` under the expected harden proof directory.
- The seed is `20261221`.
- No remote evaluation service or LangSmith host is required.

- **Run evals.** Run `control-eastfin offline-evals --seed 20261221 --data-dir <data-dir> --keep-data --eval-records <records.jsonl> --im-alerts <alerts.jsonl> --out <offline-evals.json>`. Exit code `0`.
- **Confirm records.** `<records.jsonl>` exists and contains at least nine lines: one per eval point plus the run summary record.
- **Confirm summary.** Open `<offline-evals.json>`. `summary.go_no_go` is `go`, `summary.required_passed` is `true`, and `summary.unavailable` is at least `1`.
- **Confirm OCR boundary.** The point `evidence_ocr` has `status: "unavailable"`, `required: false`, and detail containing `unavailable`.
- **Confirm PDF evidence.** The point `evidence_pdf` has `status: "pass"`, and the evidence attachment reports no uncertain fields for the text layer.
- **Confirm audit.** The audit point, replay point, calibration point, benchmark point, routing point, and approval point all report `pass`.
- **Confirm retained artifacts.** The harden artifact, IM alerts path, eval records, offline-evals result, and raw snapshot files still exist after the run.

## Gotchas

- The OCR eval point is intentionally `required: false`; it reports `unavailable`, not fail, until an OCR engine is installed and authorized.
- `go` depends on required eval points passing; unavailable non-required points do not block it.
- The eval records are local JSONL, not a remote LangSmith dataset; do not claim remote integration.
- Browser click paths remain unverified until Playwright or a browser control harness is available.
- The records file is append-only; re-running creates more records and a new run summary record under the same seed.
