## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

One deterministic execution API that every later slice calls end to end. It accepts raw source records, verification rules, mapping/rule/model version pins, and a run ID, and returns a run result containing findings, cases, evidence, confidence, and audit state. This is a prefactoring ticket: it makes the change easy by giving the whole agent a single seam to test against.

## Acceptance criteria

- [ ] The execution API is the only entry point used by the CLI, agent internals, and tests for this slice.
- [ ] A run result carries the run ID, all version pins, findings, cases, evidence, confidence, and audit state.
- [ ] Tests exercise only external behavior through the execution seam, not implementation internals.
- [ ] With no inputs, the seam returns a valid empty result and a verified audit result.

## Blocked by

None (can start immediately).

