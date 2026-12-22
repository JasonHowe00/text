# Seeded anomaly benchmark

The seeded benchmark deterministically creates six anomaly classes across GL, invoicing, contracts, bank statements, and management report exports from an empty data directory.

## Sub-features

- `seed-consistency` reproduces the same anomaly classes from seed `20261221`.
- `six-class-coverage` covers duplicate posting, classification error, timing difference, invoice-contract mismatch, missing source, and revenue overstatement.
- `csv-materialization` writes all five source exports plus the run result and audit entries.

## How to get to it (user POV)

- Run the seeded CLI: `python -m eastfin.cli run-demo --seed 20261221 --data-dir <fresh-data-dir> --keep-data --out artifacts\verify-eastfin\<RunId>-result.json`.
- The benchmark is generated only by the CLI; there is no separate generator command for users.

## Driving it with run-verify.ps1

Preconditions:

- A fresh `RunId` and nonexistent `DataDir`.
- `--seed 20261221` is fixed; period is fixed to `2026-12-01` by the generator.

- **Seed six classes.** Run the helper, then read `artifacts\verify-eastfin\<RunId>-result.json`; the `anomalies` array lists six entries whose `expected_root_cause` values cover the six expected codes.
- **Materialize five CSVs.** After the run, `artifacts\verify-eastfin\<RunId>-raw\` contains `erp_general_ledger.csv`, `invoicing.csv`, `contracts.csv`, `bank_statements.csv`, and `management_report.csv`.
- **Pin the seed.** `<RunId>-evidence.json` records `seed: 20261221`, `period: 2026-12-01`, and per-CSV SHA-256 hashes.

## Gotchas

- Do not inspect the generated CSVs inside the scratch `data-dir` after cleanup; they are copied to the `-raw` artifacts dir first.
- The expected values are the `expected_root_cause` fields of the injected anomalies, not the shorter `anomaly_class` labels; `invoice_mismatch` maps to `invoice_contract_mismatch` and `missing_source` maps to `missing_incomplete_source`.
- Do not assert CSV hashes across Python versions or platforms; pin hashes per run in evidence, not in code.
