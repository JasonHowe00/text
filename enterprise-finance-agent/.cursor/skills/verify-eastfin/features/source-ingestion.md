# Ingest raw source exports

Ingesting raw source exports turns five heterogeneous CSV exports from the general ledger, invoicing, contracts, bank statements, and management report into canonical revenue records with provenance.

## Sub-features

- `ingest-gl` loads the ERP general ledger export.
- `ingest-invoice` loads the invoicing export.
- `ingest-contract` loads the contracts export.
- `ingest-bank` loads the bank statement export.
- `ingest-mgmt` loads the management report export.
- `ingest-provenance` preserves source file, row, mapping version, raw hash, and canonical hash for every record.

## How to get to it (user POV)

- Run `control-eastfin run-demo --seed 20261221 --data-dir <data-dir> --keep-data` from the project root to write and ingest the five seeded source exports.
- Read the `run` block of the written result for the raw snapshot hash, source record count, canonical record count, and data directory.

## Driving it with control-eastfin

Preconditions:

- `doctor` reports `ready`.
- The seed is `20261221`.
- `<data-dir>` is disposable or retained, and no other verification run shares it.
- `control-eastfin` is invoked through the helper script path shown in the skill.

- **Seed and ingest.** Run `control-eastfin run-demo --seed 20261221 --data-dir <data-dir> --keep-data --out <result.json>`. Exit code `0`, and the five source CSVs are written under `<data-dir>`.
- **Confirm raw files.** List the CSV files under `<data-dir>`. Exactly five exist: the general ledger, invoicing, contracts, bank statements, and management report exports.
- **Confirm provenance.** Read `<result.json>`. The `run` block contains `source_record_count`, `canonical_record_count`, `raw_snapshot_hash`, and `data_dir`; `audit_integrity` is `true`.
- **Confirm no side effects.** Run `control-eastfin doctor` again. It still reports `ready` with the same version and rule count.

## Gotchas

- A required source export that is missing or fails mapping fails the run instead of being silently dropped.
- PDF and OCR extracts are evidence attachments, not computation sources; they cannot substitute for a structured export here.
- A run without `--data-dir` writes a temp data directory and removes it after writing the result artifact, so retained proof requires `--data-dir --keep-data`.
