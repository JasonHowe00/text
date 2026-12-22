from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Any, Iterable


class SourceKind(str, Enum):
    ERP_GL = "erp_general_ledger"
    INVOICING = "invoicing"
    CONTRACTS = "contracts"
    BANK = "bank_statements"
    MANAGEMENT_REPORT = "management_report"


@dataclass(frozen=True, slots=True)
class SourceRecord:
    record_id: str
    source_name: str
    source_kind: SourceKind
    entity: str
    period: date
    segment: str
    document_id: str | None
    counterparty: str | None
    amount: Decimal
    currency: str
    posting_date: date
    status: str
    attributes: dict[str, str] = field(default_factory=dict)
    source_file: str = ""
    row_number: int = 0
    mapping_version: str = "1.0"
    raw_hash: str = ""

    def canonical_dict(self) -> dict[str, Any]:
        return {
            "record_id": self.record_id,
            "source_name": self.source_name,
            "source_kind": self.source_kind.value,
            "entity": self.entity,
            "period": self.period.isoformat(),
            "segment": self.segment,
            "document_id": self.document_id,
            "counterparty": self.counterparty,
            "amount": str(self.amount),
            "currency": self.currency,
            "posting_date": self.posting_date.isoformat(),
            "status": self.status,
            "attributes": dict(self.attributes),
            "source_file": self.source_file,
            "row_number": self.row_number,
            "mapping_version": self.mapping_version,
            "raw_hash": self.raw_hash,
        }

    def canonical_hash(self) -> str:
        payload = json.dumps(self.canonical_dict(), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class SourceDocument:
    source_name: str
    source_kind: SourceKind
    adapter: str
    fetched_at: str
    raw_file: str
    mapping_version: str
    records: tuple[SourceRecord, ...] = field(default_factory=tuple)


def records_by_source(records: Iterable[SourceRecord]) -> dict[str, list[SourceRecord]]:
    grouped: dict[str, list[SourceRecord]] = {}
    for record in records:
        grouped.setdefault(record.source_name, []).append(record)
    return grouped


def group_records_by(
    records: Iterable[SourceRecord], fields: Iterable[str]
) -> dict[tuple[Any, ...], list[SourceRecord]]:
    grouped: dict[tuple[Any, ...], list[SourceRecord]] = {}
    field_names = tuple(fields)
    for record in records:
        values = tuple(getattr(record, name) for name in field_names)
        grouped.setdefault(values, []).append(record)
    return grouped

