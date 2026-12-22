# LangSmith deployment
LangSmith deployment uploads the offline evaluation dataset and its examples to the user's LangSmith org so the deterministic revenue slice is available for future runs, evals, projects, and replay without leaving secrets or raw source bytes in the repo.
## Sub-features
- `auth-boundary` resolves the API key from `LANGSMITH_API_KEY` or `LANGCHAIN_API_KEY` and rejects with a precise error when no key exists.
- `dataset-upload` creates the dataset in LangSmith with metadata pinned to seed, run id, strategy, source, and org.
- `example-upload` uploads one example per restored case with inputs, reference outputs, metadata, and optional split.
- `project-reference` optionally creates a project referencing the uploaded dataset when `--project-name` is provided.
- `no-secrets-in-repo` never writes the API key, org token, or raw source CSVs into the committed tree.
## How to get to it (user POV)
- Set the API key in the environment without committing it: `$env:LANGSMITH_API_KEY = "<your key>"` or set it in your shell profile.
- Deploy: `python .cursor\skills\verify-eastfin\helpers\control-eastfin.py deploy-langsmith --seed 20261221 --org-id d31ee2ba-9942-42a7-8adc-cd9ede84a306 --dataset-name eastfin-revenue-pilot --reasoning --hitl --out artifacts\verify-eastfin\deploy-langsmith\deploy.json`
- Optionally reference a project: add `--project-name eastfin-revenue-pilot --split default` to the same command.
## Driving it with control-eastfin
Preconditions: `doctor` is ready, `LANGSMITH_API_KEY` is set in the environment, the org id matches the authenticated account, and network access to `https://api.smith.langchain.com` is available.
- **A successful deploy returns.** `deploy.json` has `status: deployed`, `org_id`, `dataset_name`, `dataset_id`, `example_count`, `run_id`, `seed`, `endpoint`, and metadata with source `eastfin` and `deployed_from: revenue-pilot`.
- **Examples match the offline dataset.** `example_count` equals the number of restored demo cases, and each uploaded example carries `inputs`, `reference_outputs`, and metadata with a stable `example_id` and `semantic_key`.
- **No raw snapshots leak.** The deployer uses an owned temporary data dir when `--data-dir` is omitted and removes it in a `finally`, even when auth fails.
- **Auth failure is precise.** With no API key, the command exits `1`, `attempted: true`, `status: error`, `error_type: DeploymentAuthError`, and the error message names `LANGSMITH_API_KEY` or `LANGCHAIN_API_KEY`; the evidence file still exists.
## Gotchas
- Never embed the API key in code, tests, docs, or the feature map; set it in the environment only.
- The command uploads to the org owned by the key, not necessarily the org id in the URL; `org_id` is metadata for traceability, not an override of the key's account.
- If dataset creation succeeds but example upload fails, the dataset may already exist in LangSmith; keep the `deploy.json` error artifact and inspect the org before retrying with upsert.
- Do not pass `--data-dir` unless you want raw source CSVs retained as your own scratch; the deployer owns and removes its temporary directory when the flag is omitted.
- The repo ignores `artifacts\verify-eastfin\`, SQLite stores, scratch data, and environment files, so the uploaded dataset metadata stays in LangSmith and not in Git.
