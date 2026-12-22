# Replay audit evidence

Replaying audit evidence lets a controller or auditor regenerate a conclusion from pinned raw snapshots, canonical outputs, rule/mapping/model versions, action traces, and recorded roles, then prove that any tampering breaks the hash chain.

## Sub-features

- `record-raw` captures a raw snapshot hash for every run.
- `record-canonical` captures canonical evidence hashes per case.
- `pin-versions` pins rule, mapping, model, and benchmark seed versions.
- `action-trace` records the investigation findings and actor roles.
- `replay-equal` regenerates the same stable conclusion from the same seed and data directory.
- `tamper-fail` makes integrity or replay comparison fail when expected state changes.

## How to get to it (user POV)

- Run `control-eastfin run-demo --seed 20261221 --data-dir <data-dir> --keep-data --out <first-result.json>` once.
- Run `control-eastfin replay --seed 20261221 --data-dir <data-dir> --expect <first-result.json> --out <replay.json>` and read the `deterministic_replay` flag.
- To prove tamper detection, edit `<first-result.json>`, replay against it, and read the flag again.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- `<data-dir>` contains the retained raw source snapshot CSVs from the first run.
- `<first-result.json>` exists from that first run.

- **Replay honestly.** Run `control-eastfin replay --seed 20261221 --data-dir <data-dir> --expect <first-result.json> --out <replay.json>`. Exit code `0`.
- **Confirm replay.** Read `<replay.json>`. `deterministic_replay` is `true`, and the stable fingerprint equals the first result.
- **Confirm audit integrity.** Both result files report `audit_integrity: true` and equal `raw_snapshot_hash`.
- **Tamper.** Change a stable field, for example `schema_version`, in `<first-result.json>` and save it.
- **Confirm tamper detection.** Run `control-eastfin replay --seed 20261221 --data-dir <data-dir> --expect <first-result.json> --out <tamper.json>`. Exit code is nonzero and `deterministic_replay` is `false`.
- **Confirm evidence survived.** The raw CSV snapshots and the first result artifact still exist after replay and cleanup.

## Gotchas

- The replay fingerprint covers raw snapshot hash, record counts, seeded anomaly classes, cases, root causes, confidence, and findings. It does not compare audit timestamps, so replay determinism is proven on stable conclusions, not clock values.
- A replay without `--expect` can run but cannot prove equality to a prior run.
- Tampering with an audit entry fails hash-chain integrity even when the overall JSON still parses.
- Keep retained raw snapshots and first results outside cleanup; cleanup removes temp scratch state, never evidence.
