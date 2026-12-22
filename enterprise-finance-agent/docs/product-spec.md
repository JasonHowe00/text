# Product Specification

## Vision

Automatically parse heterogeneous financial reports and operational system
data, cross-verify multidimensional metrics, identify root causes of anomalies,
and produce structured conclusions backed by evidence chains and confidence
scores. High-risk control points support manual review and deterministic audit
playback.

## Primary users

| Role | Responsibility |
| --- | --- |
| Shared-services investigator | Runs pre-audit, reconciliations, and anomaly investigations |
| Controller / reviewer | Reviews proposed findings and challenges evidence |
| Approver | Signs off high-risk cases; cannot self-approve |
| Internal auditor | Read-only access to evidence, cases, and replay |
| Administrator | Governs connectors, roles, rules, and retention |

## Outcome specification

1. Ingest structured reports and operational system exports into a canonical
   event model with provenance.
2. Cross-verify metric-level values across sources (revenue in the first slice)
   and drill into transaction-level evidence.
3. Group related discrepancies into investigation cases with a lifecycle.
4. Attribute a primary root cause and contributing factors from a curated,
   version-controlled taxonomy.
5. Emit conclusions with composite confidence based on source quality,
   reconciliation result, evidence completeness, rule coverage, and calibrated
   model confidence.
6. Route findings by materiality and risk: active case, IM alert, or background
   review queue.
7. Maintain an immutable audit chain and allow exact replay of any conclusion.

## Non-goals for the first release

- No posting of journal entries or edits to source records by the agent.
- No autonomous deployment of verification rules.
- No auditor replacement; auditors receive read-only evidence and replay.
- No fraud conviction or legal conclusion: the agent describes evidence and
  probabilistic attribution, never a final determination.

## Success gate

Before group-wide rollout, the revenue slice must pass:

- Precision/recall benchmark on six seeded anomaly classes: duplicate posting,
  classification error, timing difference, invoice mismatch, missing source,
  and revenue overstatement.
- Audit acceptance: a sample set of high-risk cases can be reproduced
  byte-for-byte from pinned inputs and traces.
- User acceptance: investigators, controllers, and approvers complete the
  pilot workflow without external coaching.

