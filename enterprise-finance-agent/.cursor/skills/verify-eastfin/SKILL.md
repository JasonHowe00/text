---
name: verify-eastfin
description: Drive the EAST-FIN revenue cross-verification agent the way a user does: seed raw source snapshots, run deterministic verification, inspect cases and confidence, replay audit evidence, and run the six-class benchmark gate. Use when proving the agent end to end or re-verifying it after a change.
---

# Verify EAST-FIN

EAST-FIN is a CLI-driven agent with no long-running server. Every verification run starts a fresh Python process, seeds raw CSV source snapshots, canonicalizes them, runs deterministic revenue rules, groups findings into cases, attributes root causes, computes composite confidence, records an audit chain, and optionally evaluates the six-class benchmark gate.

## Launch

There is no server to keep alive. Launch means confirming the interpreter can import the package, then starting each drive in its own process.

```powershell
cd <project root>
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py doctor
```

Readiness is not a process answer. The instance is ready only when `doctor` prints JSON with `status: "ready"`, a nonzero rule count, and source mappings available. On Windows PowerShell, a matching system Python 3.10+ is already sufficient; no third-party install is required for this slice.

Teardown is process exit. Each command owns its own process and never leaves a daemon, port, or browser behind.

## Doctor

Run this read-only check first whenever anything looks off, and only drive the agent after it reports `status: "ready"`.

```powershell
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py doctor
```

Expected observable result: exit code `0` and a JSON body with the package version, loaded rule count, enabled rule count, and `source_mappings_available: true`. If the check fails, stop and report the exact output instead of driving a broken base.

## Drive

Preconditions:

- `doctor` reports `ready`.
- The run is seeded with `20261221` unless a case explicitly changes the seed.
- Raw snapshots live in a disposable or retained directory passed as `--data-dir`.
- `control-eastfin` is invoked from the project root as shown; no other wrapper is required.

Run the revenue cross-verification journey:

```powershell
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py run-demo --seed 20261221 --data-dir artifacts\verify-eastfin\run-20261221\raw --keep-data --out artifacts\verify-eastfin\run-20261221\result.json
```

Observe the resulting JSON, not just the final print line:

- Five raw source snapshot CSVs exist under the data directory.
- `injected_anomaly_count` equals `6`.
- `audit_integrity` is `true`.
- All six expected anomaly classes appear in case causes.
- Every case has a composite confidence score with its five components.

Run deterministic replay against the retained snapshots and compare it to the first result:

```powershell
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py replay --seed 20261221 --data-dir artifacts\verify-eastfin\run-20261221\raw --expect artifacts\verify-eastfin\run-20261221\result.json --out artifacts\verify-eastfin\run-20261221\replay.json
```

Expected observable result: exit code `0`, `deterministic_replay: true`, and the replay fingerprint matching the expected result.

Run the acceptance gate:

```powershell
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py benchmark --seed 20261221 --data-dir artifacts\verify-eastfin\run-20261221\raw --keep-data --out artifacts\verify-eastfin\run-20261221\benchmark.json
```

Expected observable result: per-class precision and recall of `1.0` for all six classes, overall `go_no_go: "go"`, and `audit_integrity: true`.

Run the phase 4 journeys with the same helper. The feature map lists the full recipes and expected evidence; the entry commands are:
```powershell
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --open
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --role reviewer --decision approve --reason "Evidence chain supports the conclusion"
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py cache-run --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --cache-db <fresh-cache.sqlite> --out artifacts\verify-eastfin\cache\cache-first.json
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py cache-run --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --cache-db <fresh-cache.sqlite> --out artifacts\verify-eastfin\cache\cache-second.json
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py eval-dataset --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --hitl --dataset-name eastfin-revenue-pilot --out-dir artifacts\verify-eastfin\eval-datasets\eastfin-revenue-pilot\ --out artifacts\verify-eastfin\eval-datasets\eastfin-revenue-pilot\summary.json
python .cursor\skills\verify-eastfin\helpers\control-eastfin.py fault-regression --seed 20261221 --data-dir <fresh-data-dir> --keep-data --retries 2 --out artifacts\verify-eastfin\fault-regression\fault-regression.json
```
Expected phase 4 observable results: HITL gates open and resolve with `status: open` then `status: resolved`; the second `cache-run` reports `subsequent_run_all_hit: true`; `eval-dataset` writes JSON, JSONL, and manifest with stable example ids; `fault-regression` reports `aggregate_recovered: true` across four scenarios.

## Evidence

Prove the real CLI path, not internal setters or test helpers. Capture the command, exit code, and the JSON body it wrote. Verify side effects alongside visible output: the five raw snapshot CSVs, the copied canonical evidence, the audit chain, and the retained result artifacts.

Required proof artifacts for this slice, all under `artifacts\verify-eastfin\run-20261221\`:

- `raw` directory containing the five source CSVs
- `result.json` for the demo run
- `replay.json` for deterministic replay
- `benchmark.json` for the acceptance gate
- `ephemeral-proof.json` proving cleanup leaves evidence behind
- `case-gate\open-review.json`, `approve-review.json`, `open-approval.json`, and `approve-approval.json` for the HITL gate journey
- `cache\cache-first.json`, `cache-second.json`, and the cache stats in evidence for semantic caching
- `eval-datasets\eastfin-revenue-pilot\eastfin-revenue-pilot.json`, the matching `.jsonl`, and `manifest.json` for LangSmith-ready datasets
- `fault-regression\fault-regression.json` for injected failure recovery across all four seams

## Cleanup

There are no processes to kill; a short-lived CLI process exits on its own. An ephemeral run with no `--data-dir` and no `--keep-data` creates a temp directory, uses it, and removes it in a `finally` block. Cleanup removes only scratch state, never proof.

Prove cleanup like this: run one ephemeral demo with no retained data, then check that no `eastfin-verify-*` directories remain in the temp root and the artifact files above still exist. Never kill by process name, never delete `artifacts` during verification cleanup.

Phase 4 uses the same rules: `case-gate`, `cache-run`, `eval-dataset`, and `fault-regression` may create `.verification-data`, scratch cache databases, and scratch out directories. Cleanup removes only the scratch data dir and any scratch cache DB owned by that run; it never removes `artifacts\verify-eastfin\` or a cache DB the skill itself placed there as evidence. After cleanup, every phase-4 artifact listed above still exists.

## Helpers

The helper script `control-eastfin.py` is the only executable harness the skill ships. It is invoked with the commands above and delegates to the CLI without relying on a modified `PATH`: it pins the project `src` directory and runs the main entry point. It does not open browsers, start servers, or mutate source systems.

No stand-in was used. The proof ran against the real local CLI on this checkout with the documented commands.
