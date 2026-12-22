from __future__ import annotations

import unittest
from decimal import Decimal

from support import make_record

from eastfin.model.canonical import SourceKind
from eastfin.model.rules import VerificationRule
from eastfin.verification.engine import VerificationEngine


def pairwise_rule(
    rule_id: str = "rev_gl_vs_invoice",
    source_a: str = "erp_general_ledger",
    source_b: str = "invoicing",
) -> VerificationRule:
    return VerificationRule(
        rule_id=rule_id,
        name="Test pairwise rule",
        metric="revenue",
        rule_type="pairwise",
        source_a=source_a,
        source_b=source_b,
        source=None,
        key_fields=("entity", "period", "segment"),
        amount_field="amount",
        tolerance=Decimal("0.01"),
        materiality_threshold=Decimal("50"),
        severity="high",
        enabled=True,
    )


class EngineTests(unittest.TestCase):
    def test_pairwise_mismatch_is_material(self):
        gl = make_record(record_id="GL1", amount="1000")
        invoice = make_record(
            record_id="INV1",
            source_name="invoicing",
            source_kind=SourceKind.INVOICING,
            amount="900",
        )
        report = VerificationEngine().run([gl, invoice], [pairwise_rule()], run_id="test")
        finding = report.findings[0]
        self.assertEqual(finding.kind, "amount_mismatch")
        self.assertTrue(finding.is_material)
        self.assertIn("GL1", finding.evidence_record_ids)

    def test_missing_source_finding(self):
        gl = make_record(record_id="GL1", amount="1000")
        report = VerificationEngine().run([gl], [pairwise_rule()], run_id="missing")
        self.assertEqual(report.findings[0].kind, "missing_source")

    def test_duplicate_rule(self):
        gl1 = make_record(record_id="GL1", amount="1000")
        gl2 = make_record(record_id="GL2", amount="1000")
        rule = VerificationRule(
            rule_id="duplicate",
            name="Duplicate test",
            metric="revenue",
            rule_type="duplicate",
            source="erp_general_ledger",
            source_a=None,
            source_b=None,
            key_fields=("entity", "period", "segment", "document_id"),
            amount_field="amount",
            tolerance=Decimal("0"),
            materiality_threshold=Decimal("0"),
            severity="high",
            enabled=True,
        )
        report = VerificationEngine().run([gl1, gl2], [rule], run_id="dup")
        self.assertEqual(report.findings[0].kind, "duplicate")

    def test_threshold_rule(self):
        mgmt = make_record(
            record_id="MGMT1",
            source_name="management_report",
            source_kind=SourceKind.MANAGEMENT_REPORT,
            amount="600",
        )
        rule = VerificationRule(
            rule_id="threshold",
            name="Threshold test",
            metric="revenue",
            rule_type="policy_threshold",
            source="management_report",
            source_a=None,
            source_b=None,
            key_fields=("entity", "period", "segment"),
            amount_field="amount",
            tolerance=Decimal("0"),
            materiality_threshold=Decimal("0"),
            severity="medium",
            enabled=True,
            threshold=Decimal("500"),
        )
        report = VerificationEngine().run([mgmt], [rule], run_id="threshold")
        self.assertEqual(report.findings[0].kind, "threshold_breach")


if __name__ == "__main__":
    unittest.main()
