from __future__ import annotations

import csv
import hashlib
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from eastfin.model.canonical import SourceKind, SourceRecord


class CsvSourceAdapter:
    """Reads a mapped CSV export into canonical source records."""

    def __init__(
        self,
        source_name: str,
        source_kind: SourceKind,
        path: str | Path,
        mapping: dict[str, str],
        mapping_version: str = "1.0",
    ) -> None:
        self.name = source_name
        self.source_kind = source_kind
        self.path = Path(path)
        self.mapping = mapping
        self.mapping_version = mapping_version

    def load(self) -> list[SourceRecord]:
        records: list[SourceRecord] = []
        with self.path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            for row_number, row in enumerate(reader, start=2):
                if not any(value for value in row.values()):
                    continue
                records.append(self._record(row, self.path.name, row_number))
        return records

    def _record(self, row: dict[str, str], source_file: str, row_number: int) -> SourceRecord:
        period = _parse_date(self._value(row, "period"))
        posting_date = _parse_date(self._value(row, "posting_date", default=str(period)))
        amount = _parse_amount(self._value(row, "amount"))
        return SourceRecord(
            record_id=self._value(row, "record_id"),
            source_name=self.name,
            source_kind=self.source_kind,
            entity=self._value(row, "entity"),
            period=period,
            segment=self._value(row, "segment", default=""),
            document_id=(self._value(row, "document_id") or None),
            counterparty=(self._value(row, "counterparty") or None),
            amount=amount,
            currency=self._value(row, "currency", default="CNY"),
            posting_date=posting_date,
            status=self._value(row, "status", default="posted"),
            attributes=_attributes(row, self.mapping),
            source_file=source_file,
            row_number=row_number,
            mapping_version=self.mapping_version,
            raw_hash=_row_hash(row),
        )

    def _value(self, row: dict[str, str], field_name: str, default: str = "") -> str:
        header = self.mapping.get(field_name)
        if not header:
            return default
        return (row.get(header) or "").strip()


def _attributes(row: dict[str, str], mapping: dict[str, str]) -> dict[str, str]:
    attributes: dict[str, str] = {}
    for canonical_field, header in mapping.items():
        if canonical_field in {
            "record_id",
            "source_name",
            "entity",
            "period",
            "segment",
            "document_id",
            "counterparty",
            "amount",
            "currency",
            "posting_date",
            "status",
        }:
            continue
        value = (row.get(header) or "").strip()
        if value:
            attributes[canonical_field] = value
    return attributes


def _parse_date(value: str) -> date:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y-%m"):
        try:
            parsed = datetime.strptime(value, fmt).date()
            if fmt == "%Y-%m":
                return parsed.replace(day=1)
            return parsed
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: {value}")


def _parse_amount(value: str) -> Decimal:
    cleaned = value.replace(",", "").replace(" ", "").strip()
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Cannot parse amount: {value}") from exc


def _row_hash(row: dict[str, str]) -> str:
    payload = "|".join(f"{key}:{row.get(key, '')}" for key in sorted(row))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()

