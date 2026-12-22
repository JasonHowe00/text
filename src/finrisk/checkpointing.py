"""Durable state persistence built on LangGraph's checkpoint savers."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver


def _checkpoint_tuple_to_dict(checkpoint_tuple: Any) -> dict[str, Any] | None:
    if checkpoint_tuple is None:
        return None
    return {
        "config": dict(checkpoint_tuple.config),
        "metadata": dict(checkpoint_tuple.metadata or {}),
        "checkpoint": dict(checkpoint_tuple.checkpoint),
        "parent_config": dict(checkpoint_tuple.parent_config) if checkpoint_tuple.parent_config else None,
        "pending_writes": list(checkpoint_tuple.pending_writes or []),
    }


class CheckpointStore:
    """High-level wrapper around LangGraph checkpoint savers.

    The same saver is handed to ``StateGraph.compile(...)`` so graph execution,
    checkpoint recovery, and time-travel queries share one durable store.
    """

    def __init__(self, saver: Any, *, owns_connection: bool = False) -> None:
        self._saver = saver
        self._owns_connection = owns_connection

    @classmethod
    def in_memory(cls) -> "CheckpointStore":
        return cls(InMemorySaver())

    @classmethod
    def from_path(cls, path: str | Path) -> "CheckpointStore":
        resolved = Path(path)
        resolved.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(resolved), check_same_thread=False)
        return cls(SqliteSaver(conn), owns_connection=True)

    @property
    def saver(self) -> Any:
        return self._saver

    @staticmethod
    def run_config(run_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": run_id}}

    @staticmethod
    def resume_config(run_id: str, checkpoint_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": run_id, "checkpoint_id": checkpoint_id}}

    def get_state(self, run_id: str) -> dict[str, Any] | None:
        checkpoint = self._saver.get(self.run_config(run_id))
        if checkpoint is None:
            return None
        return dict(checkpoint.get("channel_values") or {})

    def latest(self, run_id: str) -> dict[str, Any] | None:
        return _checkpoint_tuple_to_dict(self._saver.get_tuple(self.run_config(run_id)))

    def history(self, run_id: str, *, limit: int | None = None) -> list[dict[str, Any]]:
        return [
            _checkpoint_tuple_to_dict(t)
            for t in self._saver.list(self.run_config(run_id), limit=limit)
        ]

    def close(self) -> None:
        saver_conn = getattr(self._saver, "conn", None)
        if self._owns_connection and saver_conn is not None:
            saver_conn.close()
