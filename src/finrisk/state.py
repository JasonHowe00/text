"""Typed state shared by finance and risk agent runs."""

from __future__ import annotations

import copy
import json
from enum import Enum
from typing import Annotated, Any, Mapping, TypedDict

from finrisk.utils import new_id, utc_now_iso


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


def append_reducer(left: list[Any] | None, right: list[Any] | None) -> list[Any]:
    """LangGraph reducer that appends updates to a list channel."""
    if left is None:
        left = []
    if right is None:
        return left
    if isinstance(right, list):
        return [*left, *right]
    return [*left, right]


class FinanceState(TypedDict, total=False):
    run_id: str
    status: str
    input: dict[str, Any]
    documents: Annotated[list[dict[str, Any]], append_reducer]
    metrics: dict[str, Any]
    findings: Annotated[list[dict[str, Any]], append_reducer]
    evidence: Annotated[list[dict[str, Any]], append_reducer]
    messages: Annotated[list[dict[str, Any]], append_reducer]
    events: Annotated[list[dict[str, Any]], append_reducer]
    error: str | None


def create_initial_state(
    *,
    run_id: str | None = None,
    inputs: Mapping[str, Any] | None = None,
    actor: str = "system",
    source: str = "finrisk",
) -> FinanceState:
    """Create a fresh run state with an id, pending status, and initial ledger entry."""
    resolved_run_id = run_id or new_id("run")
    now = utc_now_iso()
    return FinanceState(
        run_id=resolved_run_id,
        status=RunStatus.PENDING.value,
        input=dict(inputs or {}),
        documents=[],
        metrics={},
        findings=[],
        evidence=[],
        messages=[],
        events=[
            {
                "event": "state.initialized",
                "run_id": resolved_run_id,
                "actor": actor,
                "occurred_at": now,
                "detail": {"source": source},
            }
        ],
        error=None,
    )


def to_plain_state(state: Mapping[str, Any]) -> dict[str, Any]:
    """Return a deep copy of state guaranteed to be a plain dict."""
    return copy.deepcopy(dict(state))


def to_json(state: Mapping[str, Any], *, indent: int = 2) -> str:
    """Serialize state to stable, readable JSON."""
    return json.dumps(to_plain_state(state), indent=indent, sort_keys=True, ensure_ascii=True)
