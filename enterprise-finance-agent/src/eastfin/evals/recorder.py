from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Iterable

from eastfin.evals.records import EvalRecord


def _eval_id(run_id: str, kind: str, scope: str, payload: dict[str, Any]) -> str:
    stable = json.dumps(
        {"run_id": run_id, "kind": kind, "scope": scope, "payload": payload},
        sort_keys=True,
        default=str,
        ensure_ascii=False,
    )
    return "evl-" + hashlib.sha256(stable.encode("utf-8")).hexdigest()[:12]


class EvalRecorder:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        run_id: str,
        kind: str,
        scope: str,
        payload: dict[str, Any],
    ) -> EvalRecord:
        record = EvalRecord(
            eval_id=_eval_id(run_id, kind, scope, payload),
            run_id=run_id,
            kind=kind,
            scope=scope,
            payload=dict(payload),
        )
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(
                json.dumps(record.to_dict(), sort_keys=True, ensure_ascii=False, default=str)
                + "\n"
            )
        return record

    def read(self) -> list[EvalRecord]:
        if not self.path.exists():
            return []
        records: list[EvalRecord] = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                payload = json.loads(line)
                records.append(
                    EvalRecord(
                        eval_id=str(payload["eval_id"]),
                        run_id=str(payload["run_id"]),
                        kind=str(payload["kind"]),
                        scope=str(payload["scope"]),
                        payload=dict(payload["payload"]),
                        created_at=str(payload["created_at"]),
                    )
                )
        return records
