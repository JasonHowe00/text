# Case gate HITL interrupts
Case gate lets a human reviewer and then an approver open, decide, and resolve review gates on a high-risk case; auditors stay read-only and a fully approved case is terminal.
## Sub-features
- `open-review-gate` opens the `case_reviewed` gate for a reviewer.
- `approve-review` approves a review and moves the case from proposed to reviewed.
- `open-approval-gate` derives the `case_approved` gate after a completed review.
- `approve-final` approves the reviewed case under segregation of duties.
- `send-back` returns a case to investigating so it can be reopened.
## How to get to it (user POV)
- Open the review gate: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --open`
- Approve the review: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --role reviewer --decision approve --reason "Evidence chain supports the conclusion"`
- Open the approval gate: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --open`
- Approve the case: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py case-gate --seed 20261221 --data-dir <fresh-data-dir> --keep-data --case-id <case-id> --role approver --decision approve --reason "Segregation of duties satisfied"`
## Driving it with control-eastfin
Preconditions: `doctor` is ready, the same `--data-dir` is used for every gate command, the case id exists in the demo result, and no prior approval gate decision exists for that case.
- **Open the review gate.** Run the `--open` command; exit code is `0`, `status` is `open`, `gate` is `case_reviewed`, and `required_role` is `reviewer`.
- **Approve the review.** Run the reviewer approve command; exit code is `0`, `status` is `resolved`, `next_status` is `reviewed`, and the interrupt decision is `approve`.
- **Open the approval gate.** Run `--open` again; exit code is `0`, `gate` is `case_approved`, and `required_role` is `approver`.
- **Approve the case.** Run the approver approve command; exit code is `0`, `status` is `resolved`, `next_status` is `approved`, and `approved_by` is `approver`.
- **Terminal state.** Run `--open` again; the command exits nonzero with `status: error` and a message that the case is already fully approved.
- **Send back.** On a fresh review gate, run `--role reviewer --decision send_back --reason "Reclassification needed"`; exit code is `0`, `next_status` is `investigating`, and a later `--open` reopens `case_reviewed`.
## Gotchas
- The same `--data-dir` must persist across all gate commands; regenerating into a different directory loses the interrupt store.
- Using `--data-dir` is required because interrupts are persisted in SQLite, not in memory.
- `auditor` cannot decide any gate; the gate rejects the role before the case can move.
- A `case_approved` approve decision makes the case terminal; do not weaken that check to allow another run.
- Never kill a long-lived process by name; the CLI exits on its own and owns only its own data directory.
- Proof artifacts stay under `artifacts\verify-eastfin\`; cleanup removes scratch data, never the evidence.
