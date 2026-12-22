## Parent

Revenue cross-verification & root-cause agent: working slice (#1)

## What to build

The pilot controller runs the six seeded anomaly classes through the full execution seam and receives a per-class precision/recall report, replay integrity confirmation, and a go/no-go recommendation for the single-entity pilot. The benchmark is deterministic and its seeded ground truth is part of the test harness.

## Acceptance criteria

- [ ] The benchmark deterministically seeds duplicate posting, classification error, timing difference, invoice mismatch, missing source, and revenue overstatement.
- [ ] Evaluation reports precision and recall per anomaly class and overall.
- [ ] The same seed reproduces the same dataset, findings, cases, confidence, and audit chain.
- [ ] A go/no-go recommendation derives from benchmark results and audit replay acceptance.
- [ ] The demo prints a benchmark summary suitable for a controller review.

## Blocked by

#6 (Confidence and audit replay)
