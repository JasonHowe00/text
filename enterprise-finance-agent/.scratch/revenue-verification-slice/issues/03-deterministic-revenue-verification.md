## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

An analyst runs the revenue verification rules and receives explicit findings for matched records, amount mismatches, missing sources, duplicate postings, and policy-threshold breaches. Each finding carries evidence record IDs, evidence signals, materiality, severity, expected versus actual values, and source pair, so no conclusion depends on an unexplainable model decision.

## Acceptance criteria

- [ ] Pairwise verification matches on explicit configured key fields with exact semantics.
- [ ] Near-matches and alternative matches are flagged as low confidence and never silently merged.
- [ ] Findings expose expected value, actual value, difference, materiality, and severity for the involved sources.
- [ ] Duplicate, missing source, mismatch, and threshold anomaly classes are detected deterministically.
- [ ] Source conflicts are represented as findings rather than silently resolved.
- [ ] The demo shows per-source and per-rule findings with evidence references.

## Blocked by

#3 (Raw source ingestion with provenance)

