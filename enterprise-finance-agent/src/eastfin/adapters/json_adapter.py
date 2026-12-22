from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Mapping

from eastfin.adapters.csv_adapter import CsvSourceAdapter


class JsonSourceAdapter(CsvSourceAdapter):
    def __init__(
        self,
        source_name: str,
        source_kind,
        path: str | Path | None = None,
        mapping: Mapping[str, str] | None = None,
        mapping_version: str = "1.0",
        payload: Iterable[Mapping[str, Any]] | None = None,
    ) -> None:
        path = path or Path("manual.json")
        super().__init__(
            source_name=source_name,
            source_kind=source_kind,
            path=path,
            mapping=dict(mapping or {}),
            mapping_version=mapping_version,
        )
        self.payload = payload

    def load(self) -> list:
        payload = list(self.payload) if self.payload is not None else _load_json(self.path)
        records = []
        for index, item in enumerate(payload, start=2):
            row = {
                self.mapping[field]: _json_value(item, key)
                for field, key in self.mapping.items()
            }
            records.append(self._record(row, self.path.name, index))
        return records


def _json_value(item: Mapping[str, Any], key: str) -> str:
    value = item.get(key, "")
    if value is None:
        return ""
    return str(value)


def _load_json(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, list):
        raise ValueError(f"Expected a JSON array at {path}")
    return payload
