# EAST-FIN verification map

This directory is the maintained source for verifying the user-facing behavior of EAST-FIN. Read the index before driving the agent, then use the matching feature file as the recipe.

## Baseline preconditions

- Launch EAST-FIN from a fresh process with project-root-relative command `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py`.
- Verify readiness with `doctor` and require `status: "ready"`, version `0.1.0`, seven loaded rules, and source mappings available.
- Use seed `20261221` so the six seeded anomaly classes are deterministic.
- Keep raw source snapshots in a disposable or retained data directory; the proof run uses `artifacts\verify-eastfin\run-20261221\raw`.
- Run every drive through the helper script, never through Python internals or test helpers.
- Never drive an instance that was not started by this verification run; short-lived CLI processes own their own state.

## Driving conventions

- Start every recipe from the baseline state unless its preconditions say otherwise.
- Treat every command as literal. Keep quoted names, flags, and seed values unchanged.
- Run terminal actions through `control-eastfin` with the exact command shown in the feature file.
- Prefer stable handles: JSON keys, exit codes, file names, and seeded anomaly IDs over screen positions or ad hoc parsers.
- Restore seeded data before a mutation run only when a recipe requires a clean state; do not remove proof artifacts during cleanup.

## Proof and skip reporting

- Capture the user action and the resulting state, not only the final JSON line.
- CLI proof includes the command, stdout or written artifact, and exit code.
- Mutation proof includes a second read-only view of the stored value: raw snapshot hashes, canonical hashes, replay comparison, or audit integrity.
- Record the feature ID and entry point used with every artifact.
- Report an unreachable path with the attempted command and the unmet precondition.
- Do not report a skipped entry point as verified through a different path.
- When a feature has a browser click path and no browser control harness, report that path as unverified; Node or CLI core proof is not UI proof.

## Feature entry contract

Each feature file starts with an H1 title and one paragraph describing the user-visible behavior. It then uses exactly four H2 sections in this order.

1. `Sub-features` lists short IDs with one line for each behavior.
2. `How to get to it (user POV)` lists every user entry point.
3. `Driving it with control-eastfin` starts with `Preconditions:` and uses labeled bullets that pair each user action with an exact command and observable result.
4. `Gotchas` lists traps that can waste or invalidate a verification run.

Keep implementation details out of the map. Name only user paths, stable handles, required state, commands, and observable proof.

## Features

- [Ingest raw source exports](./source-ingestion.md) covers seeding the five raw source snapshots and verifying provenance.
- [Cross-verify revenue](./revenue-cross-verification.md) covers running the deterministic findings through the demo.
- [Investigate cases](./investigation-cases.md) covers grouped cases, root causes, confidence, and review roles.
- [Replay audit evidence](./audit-replay.md) covers deterministic replay and tamper detection.
- [Run the benchmark gate](./benchmark-gate.md) covers six-class precision/recall and the go/no-go decision.
- [Run offline evals](./offline-evals.md) covers local eval points, JSONL records, deterministic go/no-go, and the OCR boundary.
- [Work with cases in the workbench](./workbench-ui.md) covers case queue, evidence view, review gates, approval, action/archive, and replay panel; the browser click path remains unverified until a browser control harness is available.
- [Case gate HITL interrupts](./case-gate-hitl.md) covers open/review/approve/send-back gates with reviewer, approver, and auditor roles.
- [Semantic cache](./semantic-cache.md) covers normalized semantic keys, cold first run, all-hit second run, stats, and invalidation.
- [LangSmith evaluation datasets](./langsmith-eval-datasets.md) covers offline JSON/JSONL/manifest generation with stable example IDs and expected answers.
- [Fault-injection regression](./fault-injection-regression.md) covers one-shot failure injection and recovery across adapter, engine, audit, and interrupt seams.
- [LangSmith deployment](./langsmith-deployment.md) covers attempting a real dataset/examples/project upload under the org boundary and reporting auth failures precisely.
