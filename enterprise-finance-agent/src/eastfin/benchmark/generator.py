from __future__ import annotations

import csv
import random
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from eastfin.model.canonical import SourceKind, SourceRecord


@dataclass(frozen=True, slots=True)
class InjectedAnomaly:
    anomaly_id: str
    anomaly_class: str
    entity: str
    period: date
    segment: str
    source: str
    expected_root_cause: str
    description: str


@dataclass(frozen=True, slots=True)
class BenchmarkDataset:
    records: tuple[SourceRecord, ...]
    injected_anomalies: tuple[InjectedAnomaly, ...]

    def write_csvs(self, directory: str | Path) -> dict[str, Path]:
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        paths: dict[str, Path] = {}
        headers = [
            "record_id",
            "entity",
            "period",
            "segment",
            "document_id",
            "counterparty",
            "amount",
            "currency",
            "posting_date",
            "status",
            "evidence_signal",
        ]
        for source_name in sorted({record.source_name for record in self.records}):
            path = target / f"{source_name}.csv"
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=headers)
                writer.writeheader()
                for record in sorted(
                    (item for item in self.records if item.source_name == source_name),
                    key=lambda item: item.record_id,
                ):
                    writer.writerow(
                        {
                            "record_id": record.record_id,
                            "entity": record.entity,
                            "period": record.period.isoformat(),
                            "segment": record.segment,
                            "document_id": record.document_id or "",
                            "counterparty": record.counterparty or "",
                            "amount": str(record.amount),
                            "currency": record.currency,
                            "posting_date": record.posting_date.isoformat(),
                            "status": record.status,
                            "evidence_signal": record.attributes.get("evidence_signal", ""),
                        }
                    )
            paths[source_name] = path
        return paths


def generate_revenue_benchmark(
    seed: int = 20261221, period: date = date(2026, 12, 1)
) -> BenchmarkDataset:
    entities = ("POWERCO_NORTH", "POWERCO_EAST", "POWERCO_CENTRAL")
    segments = ("power", "water", "service")
    rng = random.Random(seed)
    base_amounts: dict[tuple[str, str], int] = {}
    for entity in entities:
        for segment in segments:
            base_amounts[(entity, segment)] = rng.randint(800_000_000, 1_800_000_000)

    sources = (
        ("GL", "erp_general_ledger", SourceKind.ERP_GL, "GLDOC"),
        ("INV", "invoicing", SourceKind.INVOICING, "INV"),
        ("CON", "contracts", SourceKind.CONTRACTS, "CON"),
        ("BANK", "bank_statements", SourceKind.BANK, "BNK"),
        ("MGMT", "management_report", SourceKind.MANAGEMENT_REPORT, "MGMT"),
    )
    records_by_id: dict[str, SourceRecord] = {}
    keyed: dict[tuple[str, str, str], dict[str, SourceRecord]] = {}
    sequence = 0

    for entity, segment in sorted(base_amounts, key=lambda item: item[0]):
        amount = Decimal(base_amounts[(entity, segment)])
        key = (entity, period.isoformat(), segment)
        keyed[key] = {}
        for kind, source_name, source_kind, prefix in sources:
            sequence += 1
            record = _make_record(
                sequence=sequence,
                kind=kind,
                source_name=source_name,
                source_kind=source_kind,
                prefix=prefix,
                entity=entity,
                period=period,
                segment=segment,
                amount=amount,
            )
            records_by_id[record.record_id] = record
            keyed[key][kind] = record

    anomalies: list[InjectedAnomaly] = []

    def collect(
        anomaly_id: str,
        anomaly_class: str,
        entity: str,
        segment: str,
        source: str,
        expected_root_cause: str,
        description: str,
    ) -> None:
        anomalies.append(
            InjectedAnomaly(
                anomaly_id=anomaly_id,
                anomaly_class=anomaly_class,
                entity=entity,
                period=period,
                segment=segment,
                source=source,
                expected_root_cause=expected_root_cause,
                description=description,
            )
        )

    north_power = ("POWERCO_NORTH", period.isoformat(), "power")
    north_water = ("POWERCO_NORTH", period.isoformat(), "water")
    north_service = ("POWERCO_NORTH", period.isoformat(), "service")
    east_power = ("POWERCO_EAST", period.isoformat(), "power")
    east_water = ("POWERCO_EAST", period.isoformat(), "water")
    east_service = ("POWERCO_EAST", period.isoformat(), "service")
    central_power = ("POWERCO_CENTRAL", period.isoformat(), "power")

    duplicate_gl = keyed[north_power]["GL"]
    records_by_id[duplicate_gl.record_id + "-DUP"] = replace(
        duplicate_gl,
        record_id=duplicate_gl.record_id + "-DUP",
        row_number=duplicate_gl.row_number + 1000,
        attributes={
            **duplicate_gl.attributes,
            "evidence_signal": "duplicate_record",
        },
    )
    collect(
        "A1",
        "duplicate_posting",
        "POWERCO_NORTH",
        "power",
        "erp_general_ledger",
        "duplicate_posting",
        "GL revenue posting for POWERCO_NORTH/power appears twice with the same document key.",
    )

    classified_gl = keyed[north_water]["GL"]
    records_by_id[classified_gl.record_id] = replace(
        classified_gl,
        segment="service",
        attributes={
            **classified_gl.attributes,
            "evidence_signal": "segment_drift",
            "expected_segment": "water",
        },
    )
    collect(
        "A2",
        "classification_error",
        "POWERCO_NORTH",
        "water",
        "erp_general_ledger",
        "classification_error",
        "GL revenue for POWERCO_NORTH/water was posted to the service segment.",
    )

    next_period = _add_months(period, 1)
    shifted_invoice = keyed[east_service]["INV"]
    records_by_id[shifted_invoice.record_id] = replace(
        shifted_invoice,
        period=next_period,
        posting_date=next_period,
        attributes={
            **shifted_invoice.attributes,
            "evidence_signal": "period_shift",
            "posted_period": next_period.isoformat(),
        },
    )
    collect(
        "A3",
        "timing_difference",
        "POWERCO_NORTH",
        "service",
        "invoicing",
        "timing_difference",
        "Invoice for POWERCO_NORTH/service was recognized in the following period.",
    )

    inflated_invoice = keyed[east_power]["INV"]
    expected_invoice_amount = inflated_invoice.amount
    records_by_id[inflated_invoice.record_id] = replace(
        inflated_invoice,
        amount=inflated_invoice.amount + int(inflated_invoice.amount * 10 / 100),
        attributes={
            **inflated_invoice.attributes,
            "evidence_signal": "contract_mismatch",
            "expected_contract_amount": str(expected_invoice_amount),
        },
    )
    collect(
        "A4",
        "invoice_mismatch",
        "POWERCO_EAST",
        "power",
        "invoicing",
        "invoice_contract_mismatch",
        "Invoiced revenue for POWERCO_EAST/power exceeds the contract and GL amount.",
    )

    missing_invoice = keyed[east_water]["INV"]
    records_by_id.pop(missing_invoice.record_id, None)
    collect(
        "A5",
        "missing_source",
        "POWERCO_EAST",
        "water",
        "invoicing",
        "missing_incomplete_source",
        "Invoice source record for POWERCO_EAST/water is absent while GL and bank records exist.",
    )

    overstated = keyed[central_power]["MGMT"]
    substantiated_amount = overstated.amount
    records_by_id[overstated.record_id] = replace(
        overstated,
        amount=overstated.amount + 250_000_000,
        attributes={
            **overstated.attributes,
            "evidence_signal": "reported_exceeds_substantiated",
            "substantiated_amount": str(substantiated_amount),
        },
    )
    collect(
        "A6",
        "revenue_overstatement",
        "POWERCO_CENTRAL",
        "power",
        "management_report",
        "revenue_overstatement",
        "Management report revenue for POWERCO_CENTRAL/power exceeds GL, invoice, contract, and bank evidence.",
    )

    return BenchmarkDataset(
        records=tuple(
            sorted(records_by_id.values(), key=lambda record: record.record_id)
        ),
        injected_anomalies=tuple(anomalies),
    )


def _make_record(
    sequence: int,
    kind: str,
    source_name: str,
    source_kind: SourceKind,
    prefix: str,
    entity: str,
    period: date,
    segment: str,
    amount: Decimal,
) -> SourceRecord:
    status = (
        "posted"
        if kind in {"GL", "BANK"}
        else "issued"
        if kind == "INV"
        else "active"
    )
    return SourceRecord(
        record_id=f"{kind}-{entity}-{sequence}",
        source_name=source_name,
        source_kind=source_kind,
        entity=entity,
        period=period,
        segment=segment,
        document_id=f"{prefix}-{entity}-{sequence}",
        counterparty=f"CLIENT-{entity}-{sequence}",
        amount=amount,
        currency="CNY",
        posting_date=period,
        status=status,
        attributes={"record_type": "revenue"},
        source_file=f"{source_name}.csv",
        row_number=sequence,
        mapping_version="1.0",
    )


def _add_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 + months
    year, month = divmod(month_index, 12)
    return date(year, month + 1, 1)
