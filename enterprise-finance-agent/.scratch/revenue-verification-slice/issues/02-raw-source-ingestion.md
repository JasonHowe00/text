## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

An analyst runs raw source exports through the execution seam and receives canonical revenue records that preserve source file, row number, mapping version, raw hash, and canonical hash. Raw and canonical snapshot hashes are recorded for every run so auditors can later prove what was received and how it was mapped.

## Acceptance criteria

- [ ] Sources for GL, invoices, contracts, bank statements, and management reports load as received and map into the canonical event model.
- [ ] Every canonical record preserves source provenance and mapping version.
- [ ] Raw snapshot and canonical snapshot hashes are present in the run result.
- [ ] Invalid or missing required fields surface as explicit data-quality findings, never silent cleanup.
- [ ] The demo produces a provenance summary that can be checked by a controller.

## Blocked by

#2 (Single execution seam and test scaffold)

