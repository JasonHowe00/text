# Architecture

## Components

```text
Source systems (ERP GL, invoicing, contracts, bank, reports)
          |
          v
Adapters (CSV/XLSX/API, read-only)
          |
          v
Canonical event model with provenance
          |
          v
Deterministic verification engine (metrics, rules, matching)
          |
          v
Root-cause analysis (curated taxonomy + LLM evidence mapping)
          |
          v
Case lifecycle + risk routing + confidence scoring
          |
          v
Workbench, IM alerts, audit-paper export
          |
          v
Immutable audit trail + deterministic replay
```

## Key decisions

| Branch | Decision |
| --- | --- |
| Positioning | Internal SOE / large-conglomerate governance agent |
| Users | Shared-services investigators; controllers/audit review |
| Architecture | Deterministic core + LLM orchestration + human sign-off |
| First slice | Revenue metric by entity/period/segment |
| Evidence | Structured sources compute; unstructured documents support |
| Rules | Declarative, versioned, regression-tested, human-deployed |
| Permissions | Agent read-only on source systems; writes proposals/audit state |
| Matching | Exact key sets; fuzzy alternatives explicitly flagged |
| Audit | Raw snapshots + canonical + traces + hash chain + replay |
| Success | Seeded benchmark, per-class precision/recall, audit acceptance |

## Data flow

1. Adapter reads a source, applies mapping version, canonicalizes records, and
   records each value's source file, row, and raw hash.
2. Rule engine filters records by source and dimension, matches them on
   explicit keys, computes differences, and classifies matched, mismatched,
   missing, duplicate, or threshold-breached findings.
3. Case service groups findings by metric, entity, period, and segment,
   assigns severity and risk, and advances lifecycle states.
4. Root-cause analyzer maps evidence patterns to curated causes.
5. Confidence scorer combines deterministic components and calibrated model
   confidence.
6. Audit chain records every phase, snapshot hash, version pin, and action.

