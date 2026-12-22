# Run the benchmark gate

Running the benchmark gate lets a controller measure the six seeded anomaly classes with per-class precision and recall, verify audit integrity, and receive an explicit go or no-go decision before rollout.

## Sub-features

- `seed-benchmark` deterministically seeds six anomaly classes from one seed.
- `run-gate` executes the full revenue verification slice.
- `per-class-precision` reports precision for duplicate posting, classification error, timing difference, invoice-contract mismatch, missing source, and revenue overstatement.
- `per-class-recall` reports recall for the same six classes.
- `replay-check` confirms deterministic replay of conclusions.
- `go-no-go` emits `go` only when audit integrity, precision, and recall all pass.

## How to get to it (user POV)

- Run `control-eastfin benchmark --seed 20261221 --data-dir <data-dir> --keep-data --out <benchmark.json>` from the project root.
- Read the `benchmark` block for per-class precision/recall and the overall go/no-go decision.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- The seed is `20261221`.
- Retained raw snapshots exist under `<data-dir>` when the gate must reproduce prior evidence.

- **Seed and run the gate.** Run `control-eastfin benchmark --seed 20261221 --data-dir <data-dir> --keep-data --out <benchmark.json>`. Exit code `0`.
- **Confirm anomaly coverage.** Read `<benchmark.json>`. The `anomalies` list contains six expected classes: duplicate posting, classification error, timing difference, invoice-contract mismatch, missing source, and revenue overstatement.
- **Confirm per-class metrics.** Read `benchmark.per_class`. Every listed class has `precision: 1.0` and `recall: 1.0`.
- **Confirm overall metrics.** Read `benchmark.overall`. Precision is `1.0`, recall is `1.0`, and `go_no_go` is `go`.
- **Confirm audit integrity.** `benchmark.audit_integrity` and `run.audit_integrity` are both `true`.
- **Confirm raw evidence.** The raw snapshot CSVs and result artifacts still exist under the retained data and artifact directories.

## Gotchas

- Changing the seed invalidates comparison with prior benchmark results; keep `20261221` for the acceptance run.
- A missing seeded class, a precision below `1.0`, a recall below `1.0`, or a failed audit chain produces `no-go`, not a quiet pass.
- A tampered expected result fails replay even when the acceptance metrics appear correct.
- Retain the raw snapshots and benchmark artifact; cleanup removes temp scratch, never evidence.
