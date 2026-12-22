# Audit integrity and replay acceptance

Audit integrity links every demo run into a hash chain over raw snapshot, canonical state, version pins, and action traces, and `replay` proves the run can be regenerated deterministically from the same seed and data directory.

## Sub-features

- `hash-chain` records an entry with previous and current hashes per case.
- `integrity-check` returns true when the chain replays without tampering.
- `replay-identity` fixes seed, run id, period, rule version, mapping version, and raw snapshot during replay.
- `tamper-detection` fails replay when expected state differs from the regenerated state.

## How to get to it (user POV)

- Run the seed demo first: `python -m eastfin.cli run-demo --seed 20261221 --data-dir <fresh-data-dir> --keep-data --out artifacts\verify-eastfin\<RunId>-result.json`.
- Replay the same run: `python -m eastfin.cli replay --seed 20261221 --data-dir <fresh-data-dir> --expect artifacts\verify-eastfin\<RunId>-result.json --out artifacts\verify-eastfin\<RunId>-replay.json`. Exit code `0` and `run.deterministic_replay: true` mean acceptance.

## Driving it with run-verify.ps1

Preconditions:

- Fresh `DataDir` and `RunId`.
- `run-demo` succeeded and produced the result JSON before `replay` runs.

- **Run the command.** Drive the helper; the transcript contains doctor, `run-demo`, and `replay` commands.
- **Persist the chain.** `<RunId>-audit.json` is copied from the result JSON and records `integrity: true` plus every audit entry.
- **Prove replay.** `<RunId>-replay.json` contains `run.deterministic_replay: true`; `<RunId>-evidence.json` records `replay_exit: 0` and `replay_deterministic: true`.
- **Prove tamper detection.** The test suite (`python -m unittest discover -s tests -v`) rewrites the expected result JSON and asserts `replay` exits nonzero with `deterministic_replay: false`.

## Gotchas

- `audit_integrity: true` proves the chain as recorded; `replay_deterministic: true` additionally proves the same seed/data re-derives the same fingerprint.
- Do not run `replay` on a data directory that was reused; deterministic acceptance depends on the exact raw snapshot bytes.
- The helper copies audit entries and raw CSVs before cleanup, so replay evidence survives even though the scratch data directory is removed.
