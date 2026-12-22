# Case lifecycle and role enforcement

Case lifecycle enforces role-based transitions and segregation of duties so investigators, reviewers, approvers, and auditors cannot act outside their accountability boundary.

## Sub-features

- `transition-rules` enforces the allowed lifecycle state map.
- `auditor-readonly` blocks auditors from transitioning cases.
- `no-self-approval` blocks approval by the investigator or reviewer.
- `owner-and-reviewer` tracks the acting roles at review and approval.

## How to get to it (user POV)

- There is no CLI or UI entry point for case transitions yet in this slice.
- Users reach lifecycle behavior today only through the tested library seam (`eastfin.model.cases` / `eastfin.service.case_service`) while the workbench is out of scope; this journey is therefore not fully user-facing yet.

## Driving it with run-verify.ps1

Preconditions:

- This feature is not driven by `run-demo` because no user command exposes transitions.
- Run `python -m unittest discover -s tests -v` from `enterprise-finance-agent` with `PYTHONPATH=src` to exercise the case model and confidence seam.

- **Exercise lifecycle.** The unit suite runs `CaseLifecycle` transitions and rejects invalid moves, auditor transitions, and self-approval.
- **Prove bounds.** Confidence scores asserted in tests stay within `[0, 1]`.
- **Report gap.** If a run tries to reach this journey through the real CLI and fails because no command exposes it, write the failure with the attempted command and the missing entry point; do not claim the library test as a user-facing proof.

## Gotchas

- This feature is intentionally marked limited: the spec delays the workbench UI until pilot hardening, so the CLI `run-demo` path must not be reported as proof of case transitions.
- Never weaken the lifecycle test to make the journey pass; the missing UI entry point is the reason for the gap.
