# MVP Backlog

Ordered by dependency. Items below the release gate are not promised in the
first pilot.

## Release gate

Seed benchmark with six anomaly classes passes per-class precision/recall
targets; audit replay acceptance; pilot user acceptance.

## P0 - agreed before implementation

- [x] Product and architecture specification
- [x] Canonical model with provenance
- [x] Adapter interface and MVP CSV adapter
- [x] Pairwise, duplicate, and policy-threshold rule engine
- [x] Root-cause taxonomy and deterministic evidence mapping
- [x] Case lifecycle with role-based transitions
- [x] Composite confidence scoring
- [x] Hash-chain audit trail
- [x] Seeded anomaly benchmark generator
- [x] Revenue demo vertical slice

## P1 - pilot hardening

- [ ] Actual system inventory and connector credentials
- [ ] Excel/API adapters for ERP GL, invoicing, contracts, bank
- [ ] Metric definition registry with versioned formulas
- [ ] Full risk-score routing and IM alert integration
- [ ] Workbench UI: case queue, evidence view, sign-off controls
- [ ] Calibration runs per entity and metric
- [ ] Benchmark expansion with real historical anomalies

## P2 - after pilot acceptance

- [ ] PDF/OCR evidence extraction with uncertainty labels
- [ ] Additional metrics: gross margin, cash flow, AR/AP outstanding
- [ ] Audit-paper export generation
- [ ] External hash-chain anchoring
- [ ] Multi-entity rollout and rule governance service

