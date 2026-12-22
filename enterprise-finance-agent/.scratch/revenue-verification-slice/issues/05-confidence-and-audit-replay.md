## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

A controller sees composite confidence with its five components, and an auditor can replay any conclusion from pinned raw snapshots, canonical outputs, rule/mapping/model versions, and action traces. A hash chain records each phase and fails integrity verification if any recorded input, version, or action is changed.

## Acceptance criteria

- [ ] Confidence is computed as an explainable composite of source quality, reconciliation result, evidence completeness, rule coverage, and calibrated model confidence.
- [ ] Confidence components and weights are exposed on each case, not hidden behind a single number.
- [ ] Audit entries include raw and canonical snapshot hashes, version pins, action traces, actor roles, and linked hashes.
- [ ] Replay regenerates the same deterministic conclusions from pinned inputs and versions.
- [ ] Tampering with an audit entry or the underlying evidence invalidates hash-chain integrity.
- [ ] The demo reports replay integrity explicitly.

## Blocked by

#5 (Case and root-cause workflow)

