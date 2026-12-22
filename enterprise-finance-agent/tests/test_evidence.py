from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eastfin.evidence import (
    PdfEvidenceExtractor,
    OcrEvidenceExtractor,
    OcrUnavailableError,
)
from eastfin.evidence._pdf import make_simple_pdf
from eastfin.evidence.pdf import EXPECTED_FIELDS


def _records() -> list[str]:
    return [
        "record_id: R1",
        "source_name: erp_general_ledger",
        "entity: POWERCO_NORTH",
        "period: 2026-12-01",
        "segment: power",
        "document_id: GLDOC-1",
        "counterparty: CLIENT1",
        "amount: 1000",
        "currency: CNY",
        "posting_date: 2026-12-01",
        "status: posted",
        "evidence_signal: ",
    ]


class EvidenceTests(unittest.TestCase):
    def test_pdf_text_evidence_extracts_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.pdf"
            path.write_bytes(make_simple_pdf(_records()))
            attachment = PdfEvidenceExtractor().extract(
                path,
                source_kind="evidence_pdf",
            )
            self.assertEqual(attachment.source_file, "evidence.pdf")
            self.assertEqual(len(attachment.content_hash), 64)
            self.assertEqual(attachment.extracted_fields["record_id"], "R1")
            self.assertEqual(attachment.extracted_fields["amount"], "1000")
            self.assertFalse(attachment.ocr_required)
            self.assertFalse(attachment.ocr_available)
            self.assertEqual(attachment.uncertain_fields, ())
            self.assertEqual(len(attachment.uncertainty_labels), len(EXPECTED_FIELDS))

    def test_pdf_without_text_requires_ocr_and_marks_uncertain(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scanned.pdf"
            path.write_bytes(make_simple_pdf([]))
            attachment = PdfEvidenceExtractor().extract(path)
            self.assertTrue(attachment.ocr_required)
            self.assertFalse(attachment.ocr_available)
            self.assertTrue(attachment.uncertain_fields)
            for label in attachment.uncertainty_labels:
                self.assertEqual(label.confidence, 0.0)
                self.assertIn("OCR engine unavailable", label.reason)

    def test_ocr_extractor_is_inert_until_authorized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.png"
            path.write_bytes(b"not an image")
            with self.assertRaises(OcrUnavailableError):
                OcrEvidenceExtractor().extract(path)

    def test_evidence_attachment_serializes_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "evidence.pdf"
            path.write_bytes(make_simple_pdf(_records()))
            attachment = PdfEvidenceExtractor().extract(path)
            payload = attachment.to_dict()
            self.assertEqual(
                set(payload),
                {
                    "source_file",
                    "source_kind",
                    "extractor",
                    "extracted_fields",
                    "uncertainty_labels",
                    "uncertain_fields",
                    "ocr_required",
                    "ocr_available",
                    "content_hash",
                },
            )
            self.assertEqual(payload["uncertain_fields"], [])


if __name__ == "__main__":
    unittest.main()
