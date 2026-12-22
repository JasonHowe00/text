# LangSmith evaluation datasets
LangSmith evaluation datasets turn the deterministic demo into offline, replayable examples with stable IDs, expected routing, confidence, reasoning, audit, and HITL review gates, ready to be uploaded to LangSmith later without secrets or network access.
## Sub-features
- `example-stability` builds the same example IDs and expected payloads from the same seed, run id, and case identity.
- `json-and-jsonl` writes both dataset JSON and JSONL with one line per example.
- `schema-manifest` records the dataset name, seed, run id, schema, example count, and written file paths.
- `expected-answer` pins expected findings, evidence signals, primary/contributing root causes, confidence components, routing, audit integrity, deterministic replay, and review gate.
- `offline-no-network` builds and writes the entire dataset without calling LangSmith or any external service.
## How to get to it (user POV)
- Generate the dataset: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py eval-dataset --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --hitl --dataset-name eastfin-revenue-pilot --out-dir artifacts\verify-eastfin\eval-datasets\eastfin-revenue-pilot\ --out artifacts\verify-eastfin\eval-datasets\eastfin-revenue-pilot\summary.json`
## Driving it with control-eastfin
Preconditions: `doctor` is ready, the data directory is fresh and retained, `--dataset-name eastfin-revenue-pilot` is fixed, and `--reasoning` and `--hitl` are enabled.
- **Dataset JSON exists.** Run the command; `artifacts\verify-eastfin\eval-datasets\eastfin-revenue-pilot\eastfin-revenue-pilot.json` exists and contains one example per restored case.
- **JSONL exists.** The matching `.jsonl` file exists with the same example count and one JSON object per line.
- **Manifest exists.** `manifest.json` exists and lists `dataset_name`, `seed`, `run_id`, `schema`, `example_count`, and the two file paths.
- **Example IDs are stable.** Rebuilding into a fresh `--out-dir` with the same seed and run id produces identical `example_id` values and expected payloads.
- **Expected includes phase 3 and 4.** Every expected answer contains `primary_root_cause`, `contributing_causes`, confidence score/components/weights, routing, `audit.integrity`, `audit.replay_deterministic`, `reasoning.strategy`, `review_gate`, and `required_role`.
- **No network call.** The command completes offline and writes only local artifacts; the manifest marks the dataset as generated for `eastfin-revenue-pilot`.
## Gotchas
- Do not upload this dataset to LangSmith from the skill itself; upload is a separate external-boundary step that requires credentials and network access.
- `expected` never includes timestamps or random ids, so replay comparisons stay byte-stable.
- Rebuilding into the same `--out-dir` overwrites files; use a fresh out dir when comparing two versions.
- Use the same seed and data dir as the demo run so `run_id`, `replay_key`, and semantic keys line up.
- Cleanup removes scratch data only; the dataset files under `artifacts\verify-eastfin\eval-datasets\` survive.
