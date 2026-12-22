from typing import Any

from langgraph.graph import END, START, StateGraph

from finrisk.audit import AuditStatus, SqliteAuditLog
from finrisk.checkpointing import CheckpointStore
from finrisk.runtime import AgentRuntime, logged_node
from finrisk.state import FinanceState


def build_demo_graph(audit_log):
    builder = StateGraph(FinanceState)

    @logged_node("normalize", audit_log, source="test")
    def normalize(state: FinanceState) -> dict[str, Any]:
        return {
            "documents": [{"source": "gl", "amount": 1000.0}],
            "metrics": {"revenue": 1000.0},
            "status": "running",
        }

    @logged_node("verify", audit_log, source="test")
    def verify(state: FinanceState) -> dict[str, Any]:
        return {"findings": [{"metric": "revenue", "difference": 0.02}]}

    @logged_node("finalize", audit_log, source="test")
    def finalize(state: FinanceState) -> dict[str, Any]:
        return {"status": "completed"}

    builder.add_node("normalize", normalize)
    builder.add_node("verify", verify)
    builder.add_node("finalize", finalize)
    builder.add_edge(START, "normalize")
    builder.add_edge("normalize", "verify")
    builder.add_edge("verify", "finalize")
    builder.add_edge("finalize", END)
    return builder


def test_runtime_invokes_and_audits(tmp_path):
    audit_log = SqliteAuditLog(tmp_path / "runtime-audit.sqlite")
    checkpoints = CheckpointStore.from_path(tmp_path / "runtime-checkpoints.sqlite")
    runtime = AgentRuntime(
        build_demo_graph(audit_log),
        checkpointer=checkpoints,
        audit_log=audit_log,
    )

    result = runtime.invoke(
        {"report": "period-2024q3.csv"},
        run_id="run-demo-1",
    )
    assert result["status"] == "completed"
    assert [doc["source"] for doc in result["documents"]] == ["gl"]
    assert result["findings"][0]["metric"] == "revenue"

    graph_events = audit_log.query(run_id="run-demo-1", action="graph.invoke")
    assert [event.status for event in graph_events] == [
        AuditStatus.STARTED,
        AuditStatus.SUCCEEDED,
    ]
    node_events = audit_log.query(run_id="run-demo-1", action="node.normalize")
    assert node_events[-1].status == AuditStatus.SUCCEEDED
    assert len(checkpoints.history("run-demo-1")) >= 1
    assert runtime.get_state("run-demo-1")["status"] == "completed"

    runtime.close()


def test_runtime_persists_state_after_reopen(tmp_path):
    db = tmp_path / "persist.sqlite"
    audit_path = tmp_path / "persist-audit.sqlite"

    audit_log = SqliteAuditLog(audit_path)
    runtime = AgentRuntime(
        build_demo_graph(audit_log),
        CheckpointStore.from_path(db),
        audit_log,
    )
    runtime.invoke({"report": "old.csv"}, run_id="run-persist")
    runtime.close()

    audit_reopened = SqliteAuditLog(audit_path)
    runtime_reopened = AgentRuntime(
        build_demo_graph(audit_reopened),
        CheckpointStore.from_path(db),
        audit_reopened,
    )
    state = runtime_reopened.get_state("run-persist")
    assert state["status"] == "completed"
    assert len(runtime_reopened.history("run-persist")) >= 1
    runtime_reopened.close()
