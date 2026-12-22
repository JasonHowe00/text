from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from finrisk.checkpointing import CheckpointStore
from finrisk.state import append_reducer


class DemoState(TypedDict, total=False):
    run_id: str
    count: int
    logs: Annotated[list[str], append_reducer]


def increment(state: DemoState) -> dict:
    return {"count": state.get("count", 0) + 1, "logs": ["increment"]}


def build_graph():
    builder = StateGraph(DemoState)
    builder.add_node("increment", increment)
    builder.add_edge(START, "increment")
    builder.add_edge("increment", END)
    return builder


def test_in_memory_checkpoint():
    store = CheckpointStore.in_memory()
    graph = build_graph().compile(checkpointer=store.saver)
    graph.invoke(
        {"run_id": "run-in-memory", "count": 0},
        config=store.run_config("run-in-memory"),
    )
    state = store.get_state("run-in-memory")
    assert state["count"] == 1
    assert state["logs"] == ["increment"]
    assert len(store.history("run-in-memory")) >= 1


def test_sqlite_checkpoint_survives_reopen(tmp_path):
    db = tmp_path / "checkpoints.sqlite"
    store = CheckpointStore.from_path(db)
    graph = build_graph().compile(checkpointer=store.saver)
    graph.invoke(
        {"run_id": "run-durable", "count": 0},
        config=store.run_config("run-durable"),
    )
    assert store.get_state("run-durable")["count"] == 1
    store.close()

    reopened = CheckpointStore.from_path(db)
    reopened_state = reopened.get_state("run-durable")
    assert reopened_state["count"] == 1
    assert reopened_state["logs"] == ["increment"]
    latest = reopened.latest("run-durable")
    assert latest["checkpoint"]["channel_values"]["count"] == 1
    reopened.close()
