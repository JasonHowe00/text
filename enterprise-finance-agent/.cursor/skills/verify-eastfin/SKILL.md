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

## Evidence

Prove the real CLI path, not internal setters or test helpers. Capture the command, exit code, and the JSON body it wrote. Verify side effects alongside visible output: the five raw snapshot CSVs, the copied canonical evidence, the audit chain, and the retained result artifacts.

Required proof artifacts for this slice, all under `artifacts\verify-eastfin\run-20261221\`:

- `raw` directory containing the five source CSVs
- `result.json` for the demo run
- `replay.json` for deterministic replay
- `benchmark.json` for the acceptance gate
- `ephemeral-proof.json` proving cleanup leaves evidence behind

## Cleanup

There are no processes to kill; a short-lived CLI process exits on its own. An ephemeral run with no `--data-dir` and no `--keep-data` creates a temp directory, uses it, and removes it in a `finally` block. Cleanup removes only scratch state, never proof.

Prove cleanup like this: run one ephemeral demo with no retained data, then check that no `eastfin-verify-*` directories remain in the temp root and the artifact files above still exist. Never kill by process name, never delete `artifacts` during verification cleanup.

## Helpers

The helper script `control-eastfin.py` is the only executable harness the skill ships. It is invoked with the commands above and delegates to the CLI without relying on a modified `PATH`: it pins the project `src` directory and runs the main entry point. It does not open browsers, start servers, or mutate source systems.

No stand-in was used. The proof ran against the real local CLI on this checkout with the documented commands.
