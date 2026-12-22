# Source ingestion and provenance

Source ingestion loads the generated CSVs through the CSV adapter with an explicit mapping version and preserves provenance fields on every canonical record.

## Sub-features

- `csv-mapping` maps raw columns through the configured mapping.
- `raw-snapshot-retention` keeps raw export bytes and a stable raw-snapshot hash.
- `record-provenance` carries source name, source kind, source file, row number, mapping version, and raw hash onto canonical records.

## How to get to it (user POV)

- The CLI performs ingestion automatically: `python -m eastfin.cli run-demo --seed 20261221 --data-dir <fresh-data-dir> --keep-data --out artifacts\verify-eastfin\<RunId>-result.json`.
- Users see the outcome through the result JSON, audit entries, and retained raw CSVs; there is no separate import command.

## Driving it with run-verify.ps1

Preconditions:

- Fresh `DataDir` and `RunId`.
- `src\eastfin\adapters\csv_adapter.py` exists; the five raw CSVs exist after `run-demo`.

- **Generate raw exports.** Run the helper; the scratch `DataDir` is fully populated by the CLI.
- **Reload through the adapter.** The CLI loads each CSV via `CsvSourceAdapter` before verification; only loaded records enter the engine, and `run.source_record_count` reflects them.
- **Preserve provenance.** `<RunId>-audit.json` records the raw snapshot hash, canonical hash, mapping version, and rule version pins; `<RunId>-evidence.json` records each raw CSV's size and SHA-256.

## Gotchas

- The benchmark CSVs live in scratch state until the helper copies them into `artifacts\verify-eastfin\<RunId>-raw\`; cleanup removes the scratch copies only.
- `raw_hash` on a canonical record is the adapter's hash of the raw CSV row. It is different from the SHA-256 of the whole CSV file, which is recorded in evidence for raw-byte retention.
- Do not treat parsed `amount` values as floats; assertions must use `Decimal` semantics.
