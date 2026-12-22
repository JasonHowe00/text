# Declarative Rule Language

Rules are JSON documents owned by finance, audit, and engineering. The agent
can propose a rule change; a human must review, test, and deploy it.

## Pairwise rule

```json
{
  "rule_id": "rev_gl_vs_invoice",
  "name": "GL revenue equals invoiced revenue",
  "rule_type": "pairwise",
  "source_a": "erp_general_ledger",
  "source_b": "invoicing",
  "key_fields": ["entity", "period", "segment"],
  "amount_field": "amount",
  "tolerance": "0.01",
  "materiality_threshold": "100000",
  "severity": "high",
  "enabled": true
}
```

## Duplicate detection rule

```json
{
  "rule_id": "gl_duplicate_posting",
  "name": "Duplicate GL posting",
  "rule_type": "duplicate",
  "source": "erp_general_ledger",
  "key_fields": ["entity", "period", "document_id", "segment"],
  "materiality_threshold": "0.01",
  "severity": "high",
  "enabled": true
}
```

## Policy threshold rule

```json
{
  "rule_id": "revenue_report_threshold",
  "name": "Management report revenue against threshold",
  "rule_type": "policy_threshold",
  "source": "management_report",
  "key_fields": ["entity", "period"],
  "threshold": "5000000000",
  "materiality_threshold": "0.01",
  "severity": "medium",
  "enabled": true
}
```

## Rule discipline

- Every rule has a unique ID, owner, source names, key fields, tolerance, and
  materiality.
- Every proposed rule change requires regression tests on seeded benchmarks.
- Rules are deployed through the governed pipeline; the agent cannot deploy.
- Rule versions are pinned per investigation and recorded in the audit chain.

