from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Iterable

from eastfin.model.canonical import SourceRecord, group_records_by


@dataclass(frozen=True, slots=True)
class MatchOutcome:
    key: tuple[str, ...]
    a_records: tuple[SourceRecord, ...]
    b_records: tuple[SourceRecord, ...]
    expected: Decimal
    actual: Decimal
    matched: bool
    missing_side: str | None

    @property
    def difference(self) -> Decimal:
        return self.expected - self.actual


class Matcher:
    """Deterministic exact-key matcher with explicit low-confidence expansion."""

    @staticmethod
    def key(record: SourceRecord, fields: Iterable[str]) -> tuple[str, ...]:
        return tuple(str(getattr(record, field)) for field in fields)

    @classmethod
    def pairwise(
        cls,
        records_a: Iterable[SourceRecord],
        records_b: Iterable[SourceRecord],
        key_fields: Iterable[str],
        amount_field: str = "amount",
        tolerance: Decimal = Decimal("0.01"),
    ) -> list[MatchOutcome]:
        records_a = tuple(records_a)
        records_b = tuple(records_b)
        groups_a = group_records_by(records_a, ())
        groups_b = group_records_by(records_b, ())
        a_index: dict[tuple[str, ...], list[SourceRecord]] = {}
        b_index: dict[tuple[str, ...], list[SourceRecord]] = {}
        for record in records_a:
            a_index.setdefault(cls.key(record, key_fields), []).append(record)
        for record in records_b:
            b_index.setdefault(cls.key(record, key_fields), []).append(record)

        outcomes: list[MatchOutcome] = []
        for key in sorted(set(a_index) | set(b_index)):
            a_records = tuple(a_index.get(key, ()))
            b_records = tuple(b_index.get(key, ()))
            expected = cls._sum(a_records, amount_field)
            actual = cls._sum(b_records, amount_field)
            missing_side = None
            if not a_records:
                missing_side = "a"
            elif not b_records:
                missing_side = "b"
            outcomes.append(
                MatchOutcome(
                    key=key,
                    a_records=a_records,
                    b_records=b_records,
                    expected=expected,
                    actual=actual,
                    matched=missing_side is None and abs(expected - actual) <= tolerance,
                    missing_side=missing_side,
                )
            )
        return outcomes

    @staticmethod
    def duplicate_groups(
        records: Iterable[SourceRecord], key_fields: Iterable[str]
    ) -> list[tuple[SourceRecord, ...]]:
        groups = group_records_by(records, ())
        index: dict[tuple[str, ...], list[SourceRecord]] = {}
        for record in records:
            index.setdefault(Matcher.key(record, key_fields), []).append(record)
        return [tuple(value) for value in index.values() if len(value) > 1]

    @staticmethod
    def _sum(records: tuple[SourceRecord, ...], amount_field: str) -> Decimal:
        return sum((getattr(record, amount_field) for record in records), Decimal("0"))

