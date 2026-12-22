# Revenue Cross-Verification Agent: Working Slice Spec

## Problem Statement

Finance shared services in SOEs and large conglomerates reconcile revenue across management reports, the general ledger, invoicing systems, contract records, and bank statements. The current state is manually tied-out spreadsheets, undocumented interpretation choices, disputed truth, and no reproducible root-cause trail. The user wants an agent that parses heterogeneous sources, cross-verifies multidimensional metrics, attributes anomalies to root causes, and leaves a defensible evidence chain for human review and audit replay. The first working slice is one entity, one period, one metric, with a real or seeded ground-truth ledger, not a broad product build.

## Solution

Build the deterministic revenue cross-verification slice with five connected parts: canonical ingestion that preserves source provenance; declarative, versioned verification rules; evidence-rich anomaly findings grouped into investigation cases; curated root-cause attribution with explanation and composite confidence; and an immutable hash-chain audit that can replay every conclusion from raw snapshots, version pins, and action traces. Human controllers and auditors review and approve high-risk cases. The agent never computes truth with an LLM, never writes to source systems, and never deploys its own rules. Success is measured on seeded anomaly classes with per-class precision/recall plus audit acceptance before any expansion.

## User Stories

1. As a shared-services investigator, I want to load raw export files from GL, invoicing, contracts, bank statements, and management reports, so that every value retains its source file, row, and mapping version.
2. As a shared-services investigator, I want source fields mapped into a canonical event model, so that cross-source verification compares the same entity, period, segment, currency, and amount semantics.
3. As a shared-services investigator, I want raw snapshots retained alongside canonical output, so that I can prove what was actually received before any cleanup or parsing.
4. As a shared-services investigator, I want revenue verified at metric level by entity, period, and segment, so that high-level exceptions can be drilled into transaction-level evidence.
5. As a shared-services investigator, I want deterministic rules to compare management report revenue, GL revenue, invoiced revenue, contract consideration, and bank receipts, so that any discrepancy is reproducible.
6. As a shared-services investigator, I want exact key-based matching by explicit fields, so that near-matches are not silently combined.
7. As a shared-services investigator, I want intentionally flagged low-confidence alternative matches, so that possible linkage issues are visible instead of hidden.
8. As a shared-services investigator, I want source conflicts surfaced with source precedence metadata, so that no system silently chooses a winner without explanation.
9. As a shared-services investigator, I want duplicate postings, amount mismatches, missing sources, classification drift, timing shifts, and invoice-contract mismatches detected, so that common revenue anomaly classes are covered.
10. As a shared-services investigator, I want materiality thresholds configured per metric, entity, and period, so that immaterial noise stays in background review instead of blocking my queue.
11. As a shared-services investigator, I want related findings grouped into investigation cases, so that one anomalous situation is reviewed once with its full evidence chain.
12. As a shared-services investigator, I want each case to have a lifecycle from new through investigating, proposed, reviewed, approved, actioned, and archived, so that responsibility and state are never ambiguous.
13. As a shared-services investigator, I want root-cause candidates drawn from a curated taxonomy, so that my team can compare, count, and audit the same cause language.
14. As a shared-services investigator, I want each root-cause recommendation tied to specific evidence, so that I can challenge the conclusion without redoing the investigation.
15. As a shared-services investigator, I want a structured draft conclusion the agent proposes, with confidence and remaining evidence gaps, so that review starts from a defensible artifact.
16. As a controller, I want to inspect the raw evidence behind any proposed high-risk finding, so that I can agree or reject based on the records, not the narrative.
17. As a controller, I want confidence broken into source quality, reconciliation result, evidence completeness, rule coverage, and calibrated model confidence, so that the score is explainable.
18. As an approver, I want high-risk cases blocked from self-approval and from approval by the reviewer, so that segregation of duties is enforced by the system.
19. As an internal auditor, I want read-only access to cases, evidence, confidence, and decision history, so that I can perform independent review without changing state.
20. As an internal auditor, I want any conclusion regenerated from the pinned raw snapshot, rule versions, mapping versions, model versions, and action traces, so that audit playback is deterministic.
21. As an internal auditor, I want the hash chain to fail verification on any tampering, so that evidence integrity is machine-checked rather than asserted.
22. As an administrator, I want role-based access with investigator, reviewer, approver, auditor, and administrator, so that permissions mirror the accountability model.
23. As an administrator, I want rules, metric formulas, and mappings to be versioned and human-deployed, so that the agent proposes change but never self-authorizes it.
24. As a finance systems owner, I want the agent to be read-only against source systems, so that it cannot post entries, edit records, or send official communications.
25. As a finance systems owner, I want LLM inference contained inside the enterprise security boundary, so that financial data and audit evidence never leave the perimeter.
26. As a finance analyst, I want PDF/OCR and unstructured reports treated as evidence attachments with uncertain extracted fields, so that unstructured input never silently becomes computational ground truth.
27. As a finance analyst, I want high-risk findings routed to IM alerts and/or active cases, while lower-risk exceptions stay in background queues, so that attention follows risk.
28. As a pilot controller, I want a seeded benchmark covering duplicate posting, classification error, timing difference, invoice mismatch, missing source, and revenue overstatement, so that release readiness is measured before real rollout.
29. As a pilot controller, I want precision and recall reported per anomaly class, so that I know where the system is trustworthy and where human review must stay conservative.
30. As a pilot controller, I want audit acceptance tested on a sample of replayable cases, so that sign-off is based on reproducibility rather than marketing metrics.
31. As a finance executive, I want group-wide expansion gated by the single-entity pilot benchmark and audit acceptance, so that scale is earned by evidence.

## Implementation Decisions

- The first working slice is revenue only, for one entity and one reporting period, with dimensions limited to entity, period, and segment.
- Sources are GL, invoicing, contracts, bank statements, and management reports. Structured exports are computation sources; unstructured documents are evidence attachments with explicit uncertainty.
- Every canonical value retains provenance: source record ID, source file, row number, mapping version, raw hash, unit, currency, entity, and period.
- A vendor-neutral adapter interface defines source discovery, read-only fetch, mapping, and provenance capture. The MVP adapter is CSV; Excel and API adapters come after the benchmark gate.
- Verification rules are declarative JSON documents with rule ID, source pair, key fields, tolerance, materiality, severity, and version. Rules are regression-tested and deployed only by humans.
- Matching is exact on explicit key sets. Fuzzy or alternative matching is allowed only as an explicitly flagged low-confidence expansion and never changes canonical identity.
- Source conflicts are represented as findings and routed for review. The system never silently selects a source winner.
- Findings are grouped into cases by metric, entity, period, and segment. Each case carries evidence record IDs, evidence signals, root causes, risk score, confidence, owner, and lifecycle state.
- Root causes come from a curated taxonomy: duplicate posting, classification error, timing difference, invoice-contract mismatch, missing or incomplete source, revenue overstatement, and data quality defect. The LLM proposes mappings; humans confirm.
- The agent architecture is deterministic core plus orchestration. The deterministic core performs all calculations; an LLM layer plans evidence gathering and drafts explanations, never calculations.
- The agent is read-only against source systems. Write access is limited to workbench state, proposed findings, case transitions authorized by role, and audit records.
- Composite confidence is calculated from configurable weights over source quality, reconciliation result, evidence completeness, rule coverage, and calibrated model confidence. Weights and thresholds are calibrated per metric and entity before release.
- High-risk control points are named per metric and workflow, with a risk score routing cases to manual review, IM alerts, or background queues.
- The audit record contains raw snapshot hashes, canonical hashes, rule/mapping/model version pins, action traces, actor roles, and linked hashes in a chain. Replay reconstructs the case from the same pinned inputs without relying on current model state.
- Case lifecycle transitions enforce role boundaries. Auditors are read-only. Approvers cannot approve their own investigation or a review they performed.
- The seeded benchmark contains exactly six injection classes against a deterministic revenue dataset, with expected root causes recorded as ground truth.
- The following choices are treated as experiment questions, not settled preferences: matching semantics beyond exact keys, SQL versus Python rule execution, root-cause mapping heuristics, confidence weight calibration, and the safest LLM role boundary. The builder must prototype the smallest version of each, run it, and recommend an option from observed precision/recall, evidence completeness, and replay correctness.
- The following choices are product or preference decisions for the user, not experiments: the actual target entity and system inventory, deployment boundary, rollout scope, approval policy specifics, IM channel choice, and workbench interaction design.

## Testing Decisions

- One test seam is preferred: the execution API that takes raw records, rule versions, mapping versions, and a run ID, and returns findings, cases, confidence, and audit entries. Tests run through that seam rather than individual internals.
- A good test observes external behavior: given a seeded discrepancy, the agent returns the expected root cause, the evidence IDs supporting it, the confidence components, and a replayable audit result; tampering with either the dataset or the audit entry breaks integrity verification.
- Test modules cover canonical mapping, exact matching, pairwise and duplicate and threshold rules, materiality routing, root-cause selection, case lifecycle role enforcement, composite confidence, and hash-chain integrity.
- Existing validation precedent does not yet exist in this codebase; the tests introduced by this slice become the pattern for future metrics and agents.
- The success gate is per-class precision/recall on the six seeded anomaly classes, plus demonstrable deterministic replay and at least one approved high-risk case workflow with distinct investigator, reviewer, and approver roles.

## Out of Scope

- Metrics beyond revenue, such as gross margin, cash flow, or AR/AP balances.
- Multi-entity or group-wide rollout before the pilot gate passes.
- Production-grade Excel, API, or direct ERP connectors before the benchmark gate.
- The full workbench UI, IM integration, and audit-paper generation are delayed to pilot hardening.
- PDF/OCR content as computational ground truth; unstructured documents remain evidence only.
- Autonomous posting, source-system writes, official communication, or independent rule deployment by the agent.
- Fraud conviction, legal opinion, or final audit determination; the agent produces evidence-based conclusions for humans to adjudicate.
- External public-LLM inference that would allow financial data or audit evidence to leave the enterprise boundary.

## Further Notes

This spec synthesizes the preceding grilling session and the sharpened prompt. The agreed principles remain governing: deterministic ground truth, human sign-off, read-only source access, curated root-cause language, explainable confidence, and exact replay. The repository currently contains the preliminary documentation and partial prototype skeleton; the implementation work starts by filling the missing prototype pieces and running the benchmark through the single execution seam. Publication of this spec as an issue will require the project issue tracker and triage label vocabulary that were not configured in this environment.
