from __future__ import annotations

from typing import Protocol, runtime_checkable

from eastfin.model.canonical import SourceKind, SourceRecord


@runtime_checkable
class SourceAdapter(Protocol):
    name: str
    source_kind: SourceKind

    def load(self) -> list[SourceRecord]:
        ...

