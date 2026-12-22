from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Iterable, Mapping

from eastfin.model.canonical import SourceRecord


def snapshot_hash(records: Iterable[SourceRecord]) -> str:
    payload = json.dumps(
        [record.canonical_dict() for record in records],
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class AuditEntry:
    sequence: int
    scope_key: str
    phase: str
    raw_snapshot_hash: str
    canonical_hash: str
    versions: Mapping[str, str]
    action_trace: tuple[str, ...]
    actor_role: str
    previous_hash: str
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    entry_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "AuditEntry":
        return cls(
            sequence=int(value["sequence"]),
            scope_key=str(value["scope_key"]),
            phase=str(value["phase"]),
            raw_snapshot_hash=str(value["raw_snapshot_hash"]),
            canonical_hash=str(value["canonical_hash"]),
            versions=dict(value.get("versions", {})),
            action_trace=tuple(value.get("action_trace", [])),
            actor_role=str(value.get("actor_role", "system")),
            previous_hash=str(value["previous_hash"]),
            created_at=str(value.get("created_at", "")),
            entry_hash=str(value.get("entry_hash", "")),
        )


class AuditTrail:
    def __init__(self, genesis_hash: str = "genesis") -> None:
        self.genesis_hash = genesis_hash
        self.entries: list[AuditEntry] = []

    def record(
        self,
        scope_key: str,
        phase: str,
        raw_snapshot_hash: str,
        canonical_hash: str,
        versions: Mapping[str, str],
        action_trace: Iterable[str] = (),
        actor_role: str = "system",
    ) -> AuditEntry:
        sequence = len(self.entries)
        previous_hash = self.entries[-1].entry_hash if self.entries else self.genesis_hash
        entry = AuditEntry(
            sequence=sequence,
            scope_key=scope_key,
            phase=phase,
            raw_snapshot_hash=raw_snapshot_hash,
            canonical_hash=canonical_hash,
            versions=dict(versions),
            action_trace=tuple(action_trace),
            actor_role=actor_role,
            previous_hash=previous_hash,
        )
        payload = self._payload(entry)
        entry = AuditEntry(
            sequence=entry.sequence,
            scope_key=entry.scope_key,
            phase=entry.phase,
            raw_snapshot_hash=entry.raw_snapshot_hash,
            canonical_hash=entry.canonical_hash,
            versions=entry.versions,
            action_trace=entry.action_trace,
            actor_role=entry.actor_role,
            previous_hash=entry.previous_hash,
            created_at=entry.created_at,
            entry_hash=self._hash(payload),
        )
        self.entries.append(entry)
        return entry

    def verify_integrity(self) -> bool:
        previous = self.genesis_hash
        for entry in self.entries:
            if entry.previous_hash != previous:
                return False
            expected = self._hash(self._payload(entry, with_hash=False))
            if entry.entry_hash != expected:
                return False
            previous = entry.entry_hash
        return True

    def to_dicts(self) -> list[dict[str, Any]]:
        return [entry.to_dict() for entry in self.entries]

    @staticmethod
    def _payload(entry: AuditEntry, with_hash: bool = False) -> dict[str, Any]:
        value = {
            "sequence": entry.sequence,
            "scope_key": entry.scope_key,
            "phase": entry.phase,
            "raw_snapshot_hash": entry.raw_snapshot_hash,
            "canonical_hash": entry.canonical_hash,
            "versions": dict(entry.versions),
            "action_trace": list(entry.action_trace),
            "actor_role": entry.actor_role,
            "previous_hash": entry.previous_hash,
        }
        if with_hash:
            value["entry_hash"] = entry.entry_hash
        return value

    @staticmethod
    def _hash(payload: Mapping[str, Any]) -> str:
        text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

