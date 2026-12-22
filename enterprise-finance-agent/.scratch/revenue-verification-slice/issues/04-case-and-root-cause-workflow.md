## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

An investigator sees related findings grouped into investigation cases, with primary and contributing root causes selected from the curated taxonomy and tied to specific evidence. Cases move through a lifecycle with investigator, reviewer, approver, and read-only auditor roles, and high-risk cases cannot be approved by the person who investigated or reviewed them.

## Acceptance criteria

- [ ] Related findings group into one case per metric, entity, period, and segment.
- [ ] Each anomalous case gets a primary root cause and contributing causes from the curated taxonomy, each tied to evidence references.
- [ ] Case transitions enforce the agreed lifecycle and role boundaries.
- [ ] High-risk cases require a distinct reviewer and approver, and no self-approval is possible.
- [ ] Auditor access is read-only and cannot change case state.
- [ ] The demo exercises a high-risk case through investigator, reviewer, and approver roles.

## Blocked by

#4 (Deterministic revenue verification)

