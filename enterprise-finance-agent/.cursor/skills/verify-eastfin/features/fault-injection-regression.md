# Fault-injection regression
Fault-injection regression proves each public seam recovers when an injected failure fires exactly once, then succeeds on retry, and reports the attempt/raised/recovered counts in machine-readable evidence.
## Sub-features
- `adapter-recovery` injects a one-shot failure into `load_source_records` and requires the demo to recover on retry.
- `engine-recovery` injects a one-shot failure into `VerificationEngine.run` and requires recovery.
- `audit-recovery` injects a one-shot failure into `AuditTrail.record` and requires the audit chain to remain intact after recovery.
- `interrupt-recovery` injects a one-shot failure into `InterruptStore.decide` and requires the HITL gate to resolve after retry.
- `reporting` captures per-target calls, raised, recovered, and fault records for every scenario.
## How to get to it (user POV)
- Run the regression: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py fault-regression --seed 20261221 --data-dir <fresh-data-dir> --keep-data --retries 2 --out artifacts\verify-eastfin\fault-regression\fault-regression.json`
## Driving it with control-eastfin
Preconditions: `doctor` is ready, the data directory is fresh, and `--retries 2` is fixed so each scenario can fail once and recover on the second attempt.
- **All scenarios recover.** Read `fault-regression.json`; `status: complete`, `aggregate_recovered: true`, and `scenarios` contains exactly four entries.
- **Each scenario reports.** Every scenario has `recovered: true`, at least one attempt, `last_error` null, and a fault report where `total_raised: 1` and `total_recovered_calls >= 1`.
- **Adapter seam.** `adapter_load_recovers` shows a fault on `adapter.load`; the first attempt fails with `ValueError: adapter load injection`, and a later attempt returns audit integrity `true`.
- **Engine seam.** `engine_recovers` shows a fault on `engine.run`; the first attempt fails with `RuntimeError: engine injection`, and recovery returns audit integrity `true`.
- **Audit seam.** `audit_record_recovers` shows a fault on `audit.record`; the first attempt fails with `ValueError: audit record injection`, and recovery still verifies the full hash chain.
- **Interrupt seam.** `interrupt_decide_recovers` shows a fault on `interrupt.decide`; the first HITL attempt fails, recovery approves the review gate, and the decision is persisted as resolved.
- **Evidence survives.** `artifacts\verify-eastfin\fault-regression\fault-regression.json` remains after cleanup, and scratch data is removed.
## Gotchas
- The regression never kills processes by name; each scenario owns a short-lived CLI run and exits on its own.
- Reuse the same `--data-dir` across scenarios and runs only when the recipe says so; the interrupt scenario specifically needs a persistent data dir and SQLite interrupt store.
- `recovered_calls` can exceed `raised` because the scenario function itself calls the seam multiple times during a successful run; assert `total_raised == 1` and `recovered_calls >= 1`, not an exact recovered count.
- Do not treat `dry-run` or test mode as proof: this harness observes real side effects (CSVs written, audit chain, interrupt decisions) and does not skip them.
- Cleanup never removes `artifacts\verify-eastfin\`; proof artifacts survive teardown.
