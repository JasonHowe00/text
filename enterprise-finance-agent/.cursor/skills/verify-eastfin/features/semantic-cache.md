# Semantic cache
Semantic cache stores deterministic case conclusions under normalized semantic keys so a later run with the same metric, entity, period, segment, seed, and versions reuses the cached payload instead of recomputing from scratch.
## Sub-features
- `semantic-key-normalization` normalizes scope fields and source synonyms into a stable key.
- `first-run-cold` stores a fresh payload on the first cache run.
- `second-run-hit` serves the same payload from cache on the second run.
- `invalidation` makes an invalidated key miss until it is stored again.
## How to get to it (user POV)
- Run the cache twice against the same cache database: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py cache-run --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --cache-db <fresh-cache.sqlite> --out artifacts\verify-eastfin\cache\cache-first.json`
- Run the second time with a different output file: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py cache-run --seed 20261221 --data-dir <fresh-data-dir> --keep-data --reasoning --cache-db <fresh-cache.sqlite> --out artifacts\verify-eastfin\cache\cache-second.json`
## Driving it with control-eastfin
Preconditions: `doctor` is ready, the data directory is fresh for the first run, and the same `--cache-db` is used for both runs.
- **First run is cold.** Read `cache-first.json`; `first_run_fresh` is `true`, `subsequent_run_all_hit` is `false`, and every result row reports `hit: false`, `new: true`.
- **Second run is all hits.** Read `cache-second.json`; `first_run_fresh` is `false`, `subsequent_run_all_hit` is `true`, and every result row reports `hit: true`, `new: false`.
- **Stats stay consistent.** The cache stats show one entry per semantic key, hits that match the second run, and zero invalidated keys before invalidation.
- **Invalidation misses.** After invalidation, the same key no longer returns the cached payload; the next run stores a fresh payload.
## Gotchas
- Never reuse a cache database across different seeds or versions; the semantic key includes them, so a separate key is the correct behavior.
- The same data directory must persist between runs so the raw snapshot hash used by the cache is stable.
- A second run that reports all hits still regenerates the deterministic demo payload first; the cache avoids re-storing and re-deriving the conclusion payload, not the source materialization.
- Cleanup never removes the cache database under `artifacts\verify-eastfin\`; only scratch data is removed.
