"""Audited execution wrapper around a compiled LangGraph agent."""

from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, Mapping

from langgraph.errors import GraphInterrupt
from langgraph.graph import StateGraph

from finrisk.audit import AuditLog, audit_span
from finrisk.checkpointing import CheckpointStore
from finrisk.state import create_initial_state
from finrisk.utils import new_id


def logged_node(
    name: str,
    audit_log: AuditLog,
    *,
    actor: str = "system",
    source: str = "finrisk.runtime.logged_node",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Wrap a graph node with started/succeeded/failed/interrupted audit events."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(fn)
        def wrapped(state: Mapping[str, Any], config: Mapping[str, Any] | None = None, **kwargs: Any) -> Any:
            configurable = (config or {}).get("configurable", {})
            run_id = configurable.get("thread_id") or state.get("run_id")
            with audit_span(
                audit_log,
                run_id=run_id,
                action=f"node.{name}",
                actor=actor,
                resource_type="node",
                resource_id=name,
                source=source,
                interrupt_exceptions=(GraphInterrupt,),
            ):
                parameters = inspect.signature(fn).parameters
                call_kwargs = {key: value for key, value in kwargs.items() if key in parameters}
                if "config" in parameters:
                    call_kwargs["config"] = config
                return fn(state, **call_kwargs)

        return wrapped

    return decorator


class AgentRuntime:
    """Compile a StateGraph with a checkpointer and audit every invocation."""

    def __init__(
        self,
        graph: StateGraph,
        checkpointer: CheckpointStore,
        audit_log: AuditLog,
        *,
        actor: str = "system",
        source: str = "finrisk.runtime",
    ) -> None:
        self._graph = graph.compile(checkpointer=checkpointer.saver)
        self._checkpointer = checkpointer
        self._audit_log = audit_log
        self._actor = actor
        self._source = source

    def invoke(
        self,
        inputs: Mapping[str, Any] | None = None,
        *,
        run_id: str | None = None,
        config: Mapping[str, Any] | None = None,
        actor: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        resolved_run_id = run_id or new_id("run")
        state = create_initial_state(
            run_id=resolved_run_id,
            inputs=inputs,
            actor=actor or self._actor,
            source=self._source,
        )
        resolved_config = config or self._checkpointer.run_config(resolved_run_id)
        try:
            with audit_span(
                self._audit_log,
                run_id=resolved_run_id,
                action="graph.invoke",
                actor=actor or self._actor,
                resource_type="run",
                resource_id=resolved_run_id,
                source=self._source,
                interrupt_exceptions=(GraphInterrupt,),
            ):
                result = self._graph.invoke(state, config=resolved_config, **extra)
        except GraphInterrupt:
            return self._checkpointer.get_state(resolved_run_id) or state
        if isinstance(result, dict):
            result = dict(result)
            result.setdefault("run_id", resolved_run_id)
        return result

    def resume(
        self,
        run_id: str,
        *,
        inputs: Mapping[str, Any] | None = None,
        checkpoint_id: str | None = None,
        config: Mapping[str, Any] | None = None,
        actor: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        if config is None:
            config = (
                self._checkpointer.resume_config(run_id, checkpoint_id)
                if checkpoint_id is not None
                else self._checkpointer.run_config(run_id)
            )
        try:
            with audit_span(
                self._audit_log,
                run_id=run_id,
                action="graph.resume",
                actor=actor or self._actor,
                resource_type="run",
                resource_id=run_id,
                source=self._source,
                interrupt_exceptions=(GraphInterrupt,),
            ):
                result = self._graph.invoke(inputs, config=config, **extra)
        except GraphInterrupt:
            return self._checkpointer.get_state(run_id) or {}
        return dict(result) if isinstance(result, dict) else result

    def get_state(self, run_id: str) -> dict[str, Any] | None:
        return self._checkpointer.get_state(run_id)

    def latest(self, run_id: str) -> dict[str, Any] | None:
        return self._checkpointer.latest(run_id)

    def history(self, run_id: str, *, limit: int | None = None) -> list[dict[str, Any]]:
        return self._checkpointer.history(run_id, limit=limit)

    def close(self) -> None:
        self._checkpointer.close()
        self._audit_log.close()
