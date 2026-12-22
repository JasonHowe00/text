from __future__ import annotations
import sqlite3
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Iterable, Mapping
from eastfin.model.cases import Case
def _new_id(prefix): return f"{prefix}-{uuid.uuid4().hex}"
def _utc_now_iso(): return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
class InterruptStatus(str, Enum): OPEN="open"; DECIDED="decided"; RESOLVED="resolved"
class ReviewDecisionName(str, Enum): APPROVE="approve"; REJECT="reject"; SEND_BACK="send_back"
@dataclass(frozen=True, slots=True)
class ReviewDecision:
    case_id: str
    role: str
    decision: ReviewDecisionName
    reason: str = ""
    decision_id: str = field(default_factory=lambda: _new_id("dec"))
    decided_at: str = field(default_factory=_utc_now_iso)
    def to_dict(self):
        return {"decision_id": self.decision_id, "case_id": self.case_id, "role": self.role, "decision": self.decision.value, "reason": self.reason, "decided_at": self.decided_at}
@dataclass(frozen=True, slots=True)
class ReviewInterrupt:
    interrupt_id: str
    case_id: str
    gate: str
    required_role: str
    scope_key: str = ""
    opened_at: str = field(default_factory=_utc_now_iso)
    status: InterruptStatus = InterruptStatus.OPEN
    decision: ReviewDecision | None = None
    resolved_at: str | None = None
    def to_dict(self):
        return {"interrupt_id": self.interrupt_id, "case_id": self.case_id, "gate": self.gate, "required_role": self.required_role, "scope_key": self.scope_key, "opened_at": self.opened_at, "status": self.status.value, "decision": self.decision.to_dict() if self.decision else None, "resolved_at": self.resolved_at}
@dataclass(frozen=True, slots=True)
class ReviewResult:
    interrupt: ReviewInterrupt
    decision: ReviewDecision
    resolved: bool = False
    def to_dict(self):
        return {"interrupt": self.interrupt.to_dict(), "decision": self.decision.to_dict(), "resolved": self.resolved}
class ReviewGate:
    def __init__(self, store): self._store = store
    def open(self, case, *, gate, required_role, scope_key=""):
        existing = self._store.get_open(case_id=case.case_id, gate=gate)
        if existing: return existing
        return self._store.open(case_id=case.case_id, gate=gate, required_role=required_role, scope_key=scope_key or case.replay_key)
    def decide(self, case, *, gate, required_role, decision):
        interrupt = self._store.get_open(case_id=case.case_id, gate=gate)
        if interrupt is None: raise ValueError(f"No open interrupt for case {case.case_id} at gate {gate}.")
        if decision.role != required_role: raise ValueError(f"Gate {gate} requires role {required_role!r}; got {decision.role!r}.")
        if decision.decision not in tuple(ReviewDecisionName): raise ValueError(f"Unsupported review decision: {decision.decision!r}")
        updated = self._store.decide(interrupt.interrupt_id, decision)
        return ReviewResult(interrupt=updated, decision=decision)
    def resolve(self, result):
        interrupt = result.interrupt if isinstance(result, ReviewResult) else result
        updated = self._store.resolve(interrupt.interrupt_id)
        decision = updated.decision or interrupt.decision
        if decision is None: raise ValueError("Cannot resolve an interrupt without a decision.")
        return ReviewResult(interrupt=updated, decision=decision, resolved=True)
class InterruptStore:
    _SCHEMA = "CREATE TABLE IF NOT EXISTS review_interrupts (interrupt_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, gate TEXT NOT NULL, required_role TEXT NOT NULL, scope_key TEXT NOT NULL, status TEXT NOT NULL, opened_at TEXT NOT NULL, decided_at TEXT, resolved_at TEXT, decision_id TEXT, decision_role TEXT, decision TEXT, reason TEXT); CREATE INDEX IF NOT EXISTS idx_review_case_gate ON review_interrupts(case_id, gate); CREATE INDEX IF NOT EXISTS idx_review_status ON review_interrupts(status);"
    def __init__(self, path=None):
        self._path = str(path) if path is not None else ":memory:"
        if self._path != ":memory:": Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(self._SCHEMA)
        self._lock = threading.Lock()
    @classmethod
    def in_memory(cls): return cls()
    def open(self, *, case_id, gate, required_role, scope_key=""):
        interrupt_id = _new_id("int")
        opened_at = _utc_now_iso()
        with self._lock:
            self._conn.execute("INSERT INTO review_interrupts (interrupt_id, case_id, gate, required_role, scope_key, status, opened_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (interrupt_id, case_id, gate, required_role, scope_key, InterruptStatus.OPEN.value, opened_at))
            self._conn.commit()
        return ReviewInterrupt(interrupt_id=interrupt_id, case_id=case_id, gate=gate, required_role=required_role, scope_key=scope_key, opened_at=opened_at, status=InterruptStatus.OPEN)
    def get_open(self, *, case_id=None, gate=None):
        clauses=["status = ?"]
        params=[InterruptStatus.OPEN.value]
        if case_id is not None: clauses.append("case_id = ?"); params.append(case_id)
        if gate is not None: clauses.append("gate = ?"); params.append(gate)
        sql="SELECT * FROM review_interrupts WHERE " + " AND ".join(clauses) + " ORDER BY opened_at ASC LIMIT ?"
        params.append(2)
        with self._lock: rows=self._conn.execute(sql, params).fetchall()
        return _row_to_interrupt(rows[0]) if rows else None
    def get(self, *, case_id=None, gate=None):
        clauses=[]
        params=[]
        if case_id is not None: clauses.append("case_id = ?"); params.append(case_id)
        if gate is not None: clauses.append("gate = ?"); params.append(gate)
        sql="SELECT * FROM review_interrupts"
        if clauses: sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY opened_at ASC"
        with self._lock: rows=self._conn.execute(sql, params).fetchall()
        return [_row_to_interrupt(row) for row in rows]
    def has_resolved_decision(self, case_id, gate, decision):
        resolved_decision = decision.value if isinstance(decision, ReviewDecisionName) else str(decision)
        sql = "SELECT 1 FROM review_interrupts WHERE case_id = ? AND gate = ? AND status = ? AND decision = ? ORDER BY opened_at DESC LIMIT 1"
        with self._lock: row = self._conn.execute(sql, (case_id, gate, InterruptStatus.RESOLVED.value, resolved_decision)).fetchone()
        return row is not None
    def decide(self, interrupt_id, decision):
        with self._lock:
            self._conn.execute("UPDATE review_interrupts SET status = ?, decided_at = ?, decision_id = ?, decision_role = ?, decision = ?, reason = ? WHERE interrupt_id = ?", (InterruptStatus.DECIDED.value, _utc_now_iso(), decision.decision_id, decision.role, decision.decision.value, decision.reason, interrupt_id))
            self._conn.commit()
        updated=self._get_by_id(interrupt_id)
        if updated is None: raise ValueError(f"Unknown interrupt: {interrupt_id}")
        return updated
    def resolve(self, interrupt_id):
        with self._lock:
            self._conn.execute("UPDATE review_interrupts SET status = ?, resolved_at = ? WHERE interrupt_id = ?", (InterruptStatus.RESOLVED.value, _utc_now_iso(), interrupt_id))
            self._conn.commit()
        updated=self._get_by_id(interrupt_id)
        if updated is None: raise ValueError(f"Unknown interrupt: {interrupt_id}")
        return updated
    def close(self):
        with self._lock: self._conn.close()
    def _get_by_id(self, interrupt_id):
        with self._lock: row=self._conn.execute("SELECT * FROM review_interrupts WHERE interrupt_id = ?", (interrupt_id,)).fetchone()
        return _row_to_interrupt(row) if row else None
def _row_to_interrupt(row):
    decision=None
    if row["decision_id"] is not None:
        decision=ReviewDecision(decision_id=str(row["decision_id"]), case_id=str(row["case_id"]), role=str(row["decision_role"] or ""), decision=ReviewDecisionName(str(row["decision"])), reason=str(row["reason"] or ""), decided_at=str(row["decided_at"] or ""))
    return ReviewInterrupt(interrupt_id=str(row["interrupt_id"]), case_id=str(row["case_id"]), gate=str(row["gate"]), required_role=str(row["required_role"]), scope_key=str(row["scope_key"] or ""), opened_at=str(row["opened_at"]), status=InterruptStatus(str(row["status"])), decision=decision, resolved_at=row["resolved_at"])
