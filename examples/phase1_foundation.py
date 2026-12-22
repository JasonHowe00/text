"""Phase 1 demo: checkpointer + audit logging around a small risk graph."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from langgraph.graph import END, START, StateGraph

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from finrisk.audit import SqliteAuditLog
from finrisk.checkpointing import CheckpointStore
from finrisk.runtime import AgentRuntime, logged_node
from finrisk.state import FinanceState
from finrisk.utils import new_id


def build_demo_graph(audit_log):
    builder = StateGraph(FinanceState)

    @logged_node("load", audit_log, source="example")
    def load(state: FinanceState) -> dict[str, Any]:
        return {
            "documents": [
                {
                    "source": "ledger",
                    "metric": "revenue",
                    "period": "2024Q3",
                    "amount": 1000.0,
                },
                {
                    "source": "erp",
                    "metric": "revenue",
                    "period": "2024Q3",
                    "amount": 1020.0,
                },
            ],
            "status": "running",
        }

    @logged_node("cross_check", audit_log, source="example")
    def cross_check(state: FinanceState) -> dict[str, Any]:
        docs = list(state.get("documents", []))
        amounts = [doc["amount"] for doc in docs if doc.get("metric") == "revenue"]
        difference = round(abs(amounts[0] - amounts[1]), 2) if len(amounts) == 2 else None
        return {
            "findings": [
                {
                    "metric": "revenue",
                    "period": "2024Q3",
                    "difference": difference,
                    "severity": "high" if (difference or 0) > 1 else "low",
                }
            ]
        }

    @logged_node("finalize", audit_log, source="example")
    def finalize(state: FinanceState) -> dict[str, Any]:
        return {"status": "completed"}

    builder.add_node("load", load)
    builder.add_node("cross_check", cross_check)
    builder.add_node("finalize", finalize)
    builder.add_edge(START, "load")
    builder.add_edge("load", "cross_check")
    builder.add_edge("cross_check", "finalize")
    builder.add_edge("finalize", END)
    return builder


def main() -> None:
    data_dir = Path(__file__).resolve().parent.parent / ".data"
    data_dir.mkdir(parents=True, exist_ok=True)

    audit_log = SqliteAuditLog(data_dir / "phase1-audit.sqlite")
    checkpoints = CheckpointStore.from_path(data_dir / "phase1-checkpoints.sqlite")
    runtime = AgentRuntime(build_demo_graph(audit_log), checkpoints, audit_log)

    run_id = new_id("demo")
    result = runtime.invoke({"request": "cross-verify 2024Q3 revenue"}, run_id=run_id)
    print("run_id:", result["run_id"])
    print("status:", result["status"])
    print("findings:", result["findings"])
    print("checkpoints:", len(runtime.history(run_id)))
    print("audit events:", len(audit_log.query(run_id=run_id)))

    runtime.close()


if __name__ == "__main__":
    main()
