# finrisk-agent

Enterprise finance and risk agent platform. This repository currently contains
phase 1, the foundation: typed graph state, durable checkpoints, structured
audit logging, and reusable execution utilities, all built on LangGraph 1.3.5.

## Runtime

LangGraph 1.3.5 requires Python 3.11+. The project carries a portable Python
3.11 runtime and the exact LangGraph 1.3.5 source copied from the user's
computer:

- `vendor/langgraph-1.3.5` - vendored source tree
- `.tools/python311` - isolated Python 3.11 runtime with LangGraph installed

Run tests and the example through the portable runtime:

```powershell
scripts\run-tests.ps1
scripts\example.ps1
```

To recreate the environment on a fresh machine, keep the portable Python zip
and `get-pip.py` under `.tools`, then run:

```powershell
scripts\bootstrap.ps1
```

## Phase 1 modules

- `finrisk/state.py` - `FinanceState` TypedDict, list reducers, run factories
- `finrisk/checkpointing.py` - `CheckpointStore` over LangGraph SQLite/memory savers
- `finrisk/audit.py` - append-only SQLite and JSONL audit logs plus audit spans
- `finrisk/utils.py` - retries, timeouts, safe calls, stable JSON hashing, deep merge
- `finrisk/runtime.py` - audited graph invocation, resume, and checkpoint history

## Roadmap

1. Foundation: state, checkpointer, utilities, audit logging
2. Parsing/cleaning pipeline and `compare_metrics`
3. Plan-and-Solve, ReAct, and Reflection
4. Human-in-the-loop interrupts, semantic caching, LangSmith evals, fault injection
