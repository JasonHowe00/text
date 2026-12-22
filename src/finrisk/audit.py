"""Structured, append-only audit logging for runs and control points."""

from __future__ import annotations

import json
import sqlite3
import threading
from abc import ABC, abstractmethod
from contextlib import contextmanager
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Iterator, Mapping

from finrisk.utils import new_id, utc_now_iso


class AuditStatus(str, Enum):
    STARTED = "started"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


@dataclass(frozen=True, slots=True)
class AuditEvent:
    action: str
    status: AuditStatus
    event_id: str = field(default_factory=lambda: new_id("evt"))
    run_id: str | None = None
    actor: str = "system"
    resource_type: str | None = None
    resource_id: str | None = None
    detail: dict[str, Any] = field(default_factory=dict)
    occurred_at: str = field(default_factory=utc_now_iso)
    source: str | None = None
    correlation_id: str | None = None

    @staticmethod
    def from_row(row: Mapping[str, Any]) -> "AuditEvent":
        return AuditEvent(
            event_id=row["event_id"],
            run_id=row["run_id"],
            actor=row["actor"],
            action=row["action"],
            status=AuditStatus(row["status"]),
            resource_type=row["resource_type"],
            resource_id=row["resource_id"],
            detail=json.loads(row["detail"]),
            occurred_at=row["occurred_at"],
            source=row["source"],
            correlation_id=row["correlation_id"],
        )


class AuditLog(ABC):
    """Contract for append-only audit stores supporting replay queries."""

    @abstractmethod
    def record(self, event: AuditEvent) -> AuditEvent:
        """Persist a single event and return it."""

    @abstractmethod
    def query(
        self,
        *,
        run_id: str | None = None,
        action: str | None = None,
        status: AuditStatus | str | None = None,
        since: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        """Return matching events in chronological order."""

    def record_action(
        self,
        *,
        action: str,
        status: AuditStatus,
        run_id: str | None = None,
        actor: str = "system",
        resource_type: str | None = None,
        resource_id: str | None = None,
        detail: Mapping[str, Any] | None = None,
        source: str | None = None,
        correlation_id: str | None = None,
    ) -> AuditEvent:
        return self.record(
            AuditEvent(
                action=action,
                status=status,
                run_id=run_id,
                actor=actor,
                resource_type=resource_type,
                resource_id=resource_id,
                detail=dict(detail or {}),
                source=source,
                correlation_id=correlation_id,
            )
        )

    def close(self) -> None:
        """Release any held resources; default is a no-op."""


class SqliteAuditLog(AuditLog):
    """Audit log backed by a SQLite table with run/action/status indexes."""

    _SCHEMA = """
    CREATE TABLE IF NOT EXISTS audit_events (
        event_id TEXT PRIMARY KEY,
        run_id TEXT,
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        status TEXT NOT NULL,
        resource_type TEXT,
        resource_id TEXT,
        detail TEXT NOT NULL,
        occurred_at TEXT NOT NULL,
        source TEXT,
        correlation_id TEXT
    );
    CREATE INDEX IF NOT EXISTS idx_audit_run ON audit_events(run_id);
    CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_events(action, occurred_at);
    """

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = str(path) if path is not None else ":memory:"
        if self._path != ":memory:":
            Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(self._SCHEMA)
        self._lock = threading.Lock()

    @classmethod
    def in_memory(cls) -> "SqliteAuditLog":
        return cls()

    def record(self, event: AuditEvent) -> AuditEvent:
        with self._lock:
            self._conn.execute(
                """INSERT OR IGNORE INTO audit_events
                (event_id, run_id, actor, action, status, resource_type,
                 resource_id, detail, occurred_at, source, correlation_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event.event_id,
                    event.run_id,
                    event.actor,
                    event.action,
                    event.status.value,
                    event.resource_type,
                    event.resource_id,
                    json.dumps(event.detail, sort_keys=True, ensure_ascii=True, default=str),
                    event.occurred_at,
                    event.source,
                    event.correlation_id,
                ),
            )
            self._conn.commit()
        return event

    def query(
        self,
        *,
        run_id: str | None = None,
        action: str | None = None,
        status: AuditStatus | str | None = None,
        since: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        clauses: list[str] = []
        params: list[Any] = []
        if run_id is not None:
            clauses.append("run_id = ?")
            params.append(run_id)
        if action is not None:
            clauses.append("action = ?")
            params.append(action)
        if status is not None:
            clauses.append("status = ?")
            params.append(status.value if isinstance(status, AuditStatus) else status)
        if since is not None:
            clauses.append("occurred_at >= ?")
            params.append(since)
        sql = "SELECT * FROM audit_events"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY rowid ASC LIMIT ?"
        params.append(int(limit))
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [AuditEvent.from_row(row) for row in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()


class JsonlAuditLog(AuditLog):
    """Append-only JSONL audit log for simple operational portability."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._handle = self._path.open("a+", encoding="utf-8", newline="\n")
        self._lock = threading.Lock()

    def record(self, event: AuditEvent) -> AuditEvent:
        payload = {
            "event_id": event.event_id,
            "run_id": event.run_id,
            "actor": event.actor,
            "action": event.action,
            "status": event.status.value,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "detail": event.detail,
            "occurred_at": event.occurred_at,
            "source": event.source,
            "correlation_id": event.correlation_id,
        }
        with self._lock:
            self._handle.write(json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str) + "\n")
            self._handle.flush()
        return event

    def query(
        self,
        *,
        run_id: str | None = None,
        action: str | None = None,
        status: AuditStatus | str | None = None,
        since: str | None = None,
        limit: int = 100,
    ) -> list[AuditEvent]:
        resolved_status = status.value if isinstance(status, AuditStatus) else status
        events: list[AuditEvent] = []
        with self._lock:
            self._handle.seek(0)
            for line in self._handle:
                line = line.strip()
                if not line:
                    continue
                payload = json.loads(line)
                if run_id is not None and payload.get("run_id") != run_id:
                    continue
                if action is not None and payload.get("action") != action:
                    continue
                if resolved_status is not None and payload.get("status") != resolved_status:
                    continue
                if since is not None and payload.get("occurred_at", "") < since:
                    continue
                events.append(
                    AuditEvent(
                        event_id=payload["event_id"],
                        run_id=payload.get("run_id"),
                        actor=payload["actor"],
                        action=payload["action"],
                        status=AuditStatus(payload["status"]),
                        resource_type=payload.get("resource_type"),
                        resource_id=payload.get("resource_id"),
                        detail=payload.get("detail") or {},
                        occurred_at=payload["occurred_at"],
                        source=payload.get("source"),
                        correlation_id=payload.get("correlation_id"),
                    )
                )
                if len(events) >= limit:
                    break
        return events

    def close(self) -> None:
        with self._lock:
            self._handle.close()


@contextmanager
def audit_span(
    audit_log: AuditLog,
    *,
    run_id: str | None,
    action: str,
    actor: str = "system",
    resource_type: str | None = None,
    resource_id: str | None = None,
    detail: Mapping[str, Any] | None = None,
    source: str | None = None,
    correlation_id: str | None = None,
    interrupt_exceptions: tuple[type[BaseException], ...] = (),
) -> Iterator[AuditEvent]:
    """Record started/succeeded/failed/interrupted events around a block."""
    started = audit_log.record(
        AuditEvent(
            action=action,
            status=AuditStatus.STARTED,
            run_id=run_id,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=dict(detail or {}),
            source=source,
            correlation_id=correlation_id,
        )
    )
    try:
        yield started
    except interrupt_exceptions as exc:
        audit_log.record(
            AuditEvent(
                action=action,
                status=AuditStatus.INTERRUPTED,
                run_id=run_id,
                actor=actor,
                resource_type=resource_type,
                resource_id=resource_id,
                detail={
                    **(detail or {}),
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                source=source,
                correlation_id=correlation_id,
            )
        )
        raise
    except Exception as exc:
        audit_log.record(
            AuditEvent(
                action=action,
                status=AuditStatus.FAILED,
                run_id=run_id,
                actor=actor,
                resource_type=resource_type,
                resource_id=resource_id,
                detail={
                    **(detail or {}),
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                source=source,
                correlation_id=correlation_id,
            )
        )
        raise
    else:
        audit_log.record(
            AuditEvent(
                action=action,
                status=AuditStatus.SUCCEEDED,
                run_id=run_id,
                actor=actor,
                resource_type=resource_type,
                resource_id=resource_id,
                detail=dict(detail or {}),
                source=source,
                correlation_id=correlation_id,
            )
        )
