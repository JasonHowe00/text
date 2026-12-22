import hashlib
import json
import re
import sqlite3
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping
def _new_id(prefix): return f"{prefix}-{uuid.uuid4().hex}"
def _utc_now_iso(): return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
def _normalize(value, synonyms=None):
    text = str(value).strip().lower()
    for before, after in (synonyms or {}).items():
        text = text.replace(before, after)
    return re.sub(r"[^a-z0-9._-]+", "_", text).strip("_")
SOURCE_SYNONYMS = {"erp_general_ledger": "gl", "management_report": "mgmt", "invoicing": "invoice", "bank_statements": "bank", "contracts": "contract"}
@dataclass(frozen=True, slots=True)
class SemanticKey:
    metric: str
    entity: str
    period: str
    segment: str
    strategy: str = "deterministic"
    rule_version: str = "1.0"
    mapping_version: str = "1.0"
    seed: Any = 20261221
    def to_key(self):
        values = (
            _normalize(self.metric),
            _normalize(self.entity),
            _normalize(self.period),
            _normalize(self.segment),
            _normalize(self.strategy),
            _normalize(self.rule_version),
            _normalize(self.mapping_version),
            _normalize(self.seed, SOURCE_SYNONYMS),
        )
        return "|".join(value for value in values if value)
    def to_dict(self): return asdict(self)
class SemanticCache:
    _SCHEMA = "CREATE TABLE IF NOT EXISTS semantic_cache (semantic_key TEXT PRIMARY KEY, content_hash TEXT NOT NULL, ref_run_id TEXT NOT NULL, payload_json TEXT NOT NULL, stored_at TEXT NOT NULL, hit_count INTEGER NOT NULL DEFAULT 0, last_hit_at TEXT, last_used_at TEXT, status TEXT NOT NULL); CREATE INDEX IF NOT EXISTS idx_semantic_status ON semantic_cache(status);"
    def __init__(self, path=None):
        self._path = str(path) if path is not None else ":memory:"
        if self._path != ":memory:": Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self._path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(self._SCHEMA)
        self._lock = threading.Lock()
    @classmethod
    def in_memory(cls): return cls()
    @staticmethod
    def content_hash(value):
        payload = json.dumps(value, sort_keys=True, ensure_ascii=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
    def lookup(self, semantic_key, expected_hash=None):
        with self._lock:
            row = self._conn.execute("SELECT * FROM semantic_cache WHERE semantic_key = ? AND status <> 'invalidated'", (semantic_key,)).fetchone()
        if row is None: return None
        if expected_hash is not None and row["content_hash"] != expected_hash: return None
        if row["status"] == "invalidated": return None
        now = _utc_now_iso()
        with self._lock:
            self._conn.execute("UPDATE semantic_cache SET hit_count = hit_count + 1, last_hit_at = ?, last_used_at = ?, status = 'hit' WHERE semantic_key = ?", (now, now, semantic_key))
            self._conn.commit()
        return json.loads(row["payload_json"])
    def store(self, semantic_key, content_hash, ref_run_id, payload):
        payload_json = json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str)
        now = _utc_now_iso()
        with self._lock:
            self._conn.execute("INSERT INTO semantic_cache (semantic_key, content_hash, ref_run_id, payload_json, stored_at, hit_count, last_hit_at, last_used_at, status) VALUES (?, ?, ?, ?, ?, 0, NULL, ?, 'stored') ON CONFLICT(semantic_key) DO UPDATE SET content_hash = excluded.content_hash, ref_run_id = excluded.ref_run_id, payload_json = excluded.payload_json, stored_at = excluded.stored_at, last_used_at = excluded.last_used_at, status = 'replaced'", (semantic_key, content_hash, ref_run_id, payload_json, now, now))
            self._conn.commit()
    def invalidate(self, semantic_key=None):
        with self._lock:
            if semantic_key is None:
                self._conn.execute("UPDATE semantic_cache SET status = 'invalidated'")
            else:
                self._conn.execute("UPDATE semantic_cache SET status = 'invalidated' WHERE semantic_key = ?", (semantic_key,))
            self._conn.commit()
    def stats(self):
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS entries, COALESCE(SUM(hit_count), 0) AS hits, COALESCE(SUM(CASE WHEN status = 'invalidated' THEN 1 ELSE 0 END), 0) AS invalidated FROM semantic_cache").fetchone()
        return {"entries": int(row["entries"]), "hits": int(row["hits"]), "invalidated": int(row["invalidated"])}
    def close(self):
        with self._lock: self._conn.close()
class SemanticCacheService:
    def __init__(self, cache=None): self._cache = cache or SemanticCache.in_memory()
    def get_or_compute(self, semantic_key, expected_hash, ref_run_id, producer):
        cached = self._cache.lookup(semantic_key, expected_hash=expected_hash)
        if cached is not None:
            return cached, {"hit": True, "new": False}
        payload = producer()
        self._cache.store(semantic_key, expected_hash, ref_run_id, payload)
        return payload, {"hit": False, "new": True}
