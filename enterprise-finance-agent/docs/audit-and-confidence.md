# Audit And Confidence Model

## Composite confidence

Confidence is an explainable weighted composite, calibrated per metric and
entity before go-live:

```text
score = 0.20 * source_quality
      + 0.30 * reconciliation_result
      + 0.25 * evidence_completeness
      + 0.15 * rule_coverage
      + 0.10 * calibrated_model_confidence
```

Each component is exposed in the case record with its raw value, weight, and
evidence. A score below the calibrated threshold or a high-risk control point
forces human review.

## Audit chain

Every investigation phase appends an entry containing:

- raw snapshot hash and reference
- canonical data hash
- rule, mapping, and model version pins
- action trace with actor role
- previous and current hash

Hashes form a linked chain. Integrity is verified by reconstructing each entry
and comparing hashes.

## Deterministic replay

Replay regenerates the case from raw snapshots, canonical outputs, version
pins, action traces, and the same seed. Replay does not depend on the current
model; it reruns the deterministic core and then replays the recorded
stabilized model outputs.

