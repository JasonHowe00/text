# Cross-verify revenue

Cross-verifying revenue lets an analyst run the deterministic revenue checks on the seeded raw snapshots and receive explicit findings covering management report, GL, invoicing, contracts, and bank receipts.

## Sub-features

- `verify-mgmt-gl` checks management report revenue against GL revenue.
- `verify-gl-invoice` checks GL revenue against invoiced revenue.
- `verify-invoice-contract` checks invoiced revenue against contract consideration.
- `verify-gl-bank` checks GL revenue against bank receipts.
- `verify-duplicate-posting` detects duplicate GL postings.
- `verify-threshold` flags management report amounts above a configurable threshold.
- `verify-materiality` marks each finding material or immaterial against its rule threshold.
- `verify-low-confidence` flags alternative or near matches instead of silently merging them.

## How to get to it (user POV)

- Run `control-eastfin run-demo --seed 20261221 --data-dir <data-dir> --keep-data --out <result.json>`.
- Open the `cases` list and read each case's findings, severity, materiality, expected and actual values, evidence IDs, and evidence signals.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- The seeded raw source snapshots exist under `<data-dir>`.
- The seed is `20261221`.

- **Run the checks.** Run `control-eastfin run-demo --seed 20261221 --data-dir <data-dir> --keep-data --out <result.json>`. Exit code `0`.
- **Confirm matched evidence.** Read `<result.json>`. Cases include `matched` findings with both source values and evidence record IDs.
- **Confirm anomaly detection.** The seeded six anomaly classes appear across cases: duplicate posting, classification error, timing difference, invoice-contract mismatch, missing source, and revenue overstatement.
- **Confirm materiality and severity.** Each anomalous finding carries `is_material`, `severity`, `materiality_threshold`, `difference`, and `risk_score`.
- **Confirm conflict handling.** No anomalous finding disappears into a silently chosen source; every discrepancy remains a finding with source pair and evidence.

## Gotchas

- Matching uses exact configured key fields. A near-identifier match must stay a flagged low-confidence finding, never a canonical match.
- The LLM is not allowed to perform calculations; findings come from the deterministic rules.
- A finding with `kind` `matched` is evidence, not an anomaly; do not count it as an anomaly class.
