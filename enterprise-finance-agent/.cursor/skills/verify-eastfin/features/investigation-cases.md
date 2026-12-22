# Investigate cases

Investigating cases lets a finance user see related findings grouped into one case, read primary and contributing root causes tied to evidence, review composite confidence, and move the case through the role-gated lifecycle without self-approval.

## Sub-features

- `group-case` groups findings by metric, entity, period, and segment.
- `root-cause-primary` assigns one primary root cause from the curated taxonomy.
- `root-cause-contributing` lists contributing causes tied to evidence references.
- `lifecycle-investigate` opens a case for investigation.
- `lifecycle-review` moves a proposed case to reviewed by a reviewer.
- `lifecycle-approve` approves a reviewed high-risk case by a distinct approver.
- `lifecycle-action-archive` actions and archives the approved case.
- `segregation-auditor` keeps auditor access read-only.
- `segregation-no-self-approval` blocks self-approval and reviewer-approval.
- `confidence-components` exposes the five confidence components on every case.

## How to get to it (user POV)

- Run `control-eastfin case-flow --seed 20261221 --data-dir <data-dir> --keep-data --entity POWERCO_NORTH --period 2026-12-01 --segment service --out <case-result.json>` from the project root.
- Open `case_flow` and the `cases` list in `<case-result.json>` to read the lifecycle path, root causes, confidence, roles, and evidence.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- The seed is `20261221`.
- The high-risk classification case exists at `POWERCO_NORTH`, period `2026-12-01`, segment `service`.

- **Drive the lifecycle.** Run `control-eastfin case-flow --seed 20261221 --data-dir <data-dir> --keep-data --entity POWERCO_NORTH --period 2026-12-01 --segment service --out <case-result.json>`. Exit code `0`.
- **Confirm grouping.** Read `<case-result.json>`. The `cases` list contains one case for the selected metric/entity/period/segment, and it carries the findings and evidence for that case.
- **Confirm root causes.** The selected case has `primary_root_cause` `classification_error`, contributing causes, and evidence references.
- **Confirm confidence.** The case has a bounded `confidence_score` and `confidence_components` containing source quality, reconciliation result, evidence completeness, rule coverage, and calibrated model confidence.
- **Confirm role path.** Read `case_flow.path`. The sequence moves from new to investigating, proposed, reviewed, approved, actioned, and archived, with actor roles `investigator`, `investigator`, `reviewer`, `approver`, `approver`, and `approver`.
- **Confirm segregation.** `case_flow.final_status` is `archived`, `reviewed_by` is the reviewer role, and `approved_by` is the distinct approver role; the path contains no self-approval step and no auditor transition.

## Gotchas

- Omitting entity, period, or segment makes `case-flow` select the first high-risk case. Pass the explicit identity for a deterministic drive.
- The approver cannot be the reviewer, and no actor can approve a case they investigated. Both violations fail the transition.
- Auditors have read-only access and cannot move a case to any later state.
- Case flow mutates the case state in the result. Re-run from retained raw snapshots to produce a fresh lifecycle trace.
