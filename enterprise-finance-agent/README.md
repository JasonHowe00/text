# EAST-FIN Agent

Enterprise cross-verification and root-cause agent for financial shared
services. The system ingests heterogeneous financial and operational data,
verifies metric-level consistency across sources, attributes anomalies to
curated root causes, and produces reproducible, evidence-backed conclusions
that humans review before sign-off.

This repository contains the agreed design basis from the grilling session plus
a runnable deterministic proof-of-concept for the revenue verification slice.

## What is inside

- `docs/` - product spec, architecture, rule language, audit/confidence model,
  and MVP backlog
- `src/eastfin/` - Python package with canonical model, adapters, verification
  engine, matcher, root-cause analysis, case lifecycle, confidence scoring,
  audit chain, benchmark generator, and demo CLI
- `config/` - example declarative rule, metric, and root-cause configuration
- `tests/` - unit tests for matching, verification, confidence, and audit
  integrity

## Quickstart

```powershell
python -m unittest discover -s tests -v
python -m eastfin.cli run-demo --seed 20261221
```

The demo generates a deterministic revenue benchmark with six seeded anomaly
classes, cross-verifies GL, management report, invoice, contract, and bank
records, groups findings into investigation cases, attributes root causes,
scores confidence, and writes an audit chain.

## Principles

- Deterministic verification establishes ground truth; models explain.
- Every canonical value keeps provenance to source record, mapping version,
  and raw snapshot.
- The agent is read-only against source systems and proposes changes; humans
  deploy and approve.
- Every conclusion can be regenerated from pinned inputs, rules, mappings,
  models, and action traces.
- Users: shared-services staff investigate; controllers and auditors review,
  challenge, and sign off.

