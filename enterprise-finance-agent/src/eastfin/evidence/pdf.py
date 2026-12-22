from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from eastfin.evidence._pdf import extract_text_from_simple_pdf


EXPECTED_FIELDS = (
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
    "evidence_signal",
)


@dataclass(frozen=True, slots=True)
class UncertaintyLabel:
    field: str
    value: str
    source: str
    confidence: float
    reason: str
    required: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class EvidenceAttachment:
    source_file: str
    source_kind: str
    extractor: str
    extracted_fields: dict[str, str]
    uncertainty_labels: tuple[UncertaintyLabel, ...]
    ocr_required: bool
    ocr_available: bool
    content_hash: str

    @property
    def uncertain_fields(self) -> tuple[str, ...]:
        return tuple(
            label.field for label in self.uncertainty_labels if label.confidence < 1.0
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_file": self.source_file,
            "source_kind": self.source_kind,
            "extractor": self.extractor,
            "extracted_fields": dict(self.extracted_fields),
            "uncertainty_labels": [
                label.to_dict() for label in self.uncertainty_labels
            ],
            "uncertain_fields": list(self.uncertain_fields),
            "ocr_required": self.ocr_required,
            "ocr_available": self.ocr_available,
            "content_hash": self.content_hash,
        }


class PdfEvidenceExtractor:
    name = "pdf-text"

    def extract(self, path: str | Path, source_kind: str = "evidence_pdf") -> EvidenceAttachment:
        path = Path(path)
        data = path.read_bytes()
        lines = extract_text_from_simple_pdf(data)
        fields: dict[str, str] = {}
        for line in lines:
            parsed = _line_field(line)
            if parsed:
                fields[parsed[0]] = parsed[1]

        ocr_required = not lines
        labels = [
            _label_for(field, fields, ocr_required)
            for field in EXPECTED_FIELDS
        ]
        return EvidenceAttachment(
            source_file=path.name,
            source_kind=source_kind,
            extractor=self.name,
            extracted_fields=dict(fields),
            uncertainty_labels=tuple(labels),
            ocr_required=ocr_required,
            ocr_available=False,
            content_hash=hashlib.sha256(data).hexdigest(),
        )


def _line_field(line: str) -> tuple[str, str] | None:
    if ":" not in line:
        return None
    name, value = line.split(":", 1)
    name = name.strip()
    value = value.strip()
    if not name or not name.replace("_", "").isalnum():
        return None
    return name, value


def _label_for(
    field: str,
    fields: dict[str, str],
    ocr_required: bool,
) -> UncertaintyLabel:
    if field in fields:
        return UncertaintyLabel(
            field=field,
            value=fields[field],
            source="pdf-text",
            confidence=1.0,
            reason="extracted exactly from the PDF text layer",
        )
    reason = "missing from the PDF text layer"
    if ocr_required:
        reason += "; OCR engine unavailable and not authorized"
    return UncertaintyLabel(
        field=field,
        value="",
        source="pdf-text",
        confidence=0.0,
        reason=reason,
    )
