from __future__ import annotations

import unittest

from support import make_finding

from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.model.cases import Case
from eastfin.verification.engine import VerificationReport


class ConfidenceTests(unittest.TestCase):
    def test_explainable_composite_score(self):
        case = Case(
            metric="revenue",
            entity="POWERCO_NORTH",
            period="2026-12-01",
            segment="power",
        )
        case.add_finding(
            make_finding(
                rule_id="rev_mgmt_vs_gl",
                kind="amount_mismatch",
                observed_a="1000",
                observed_b="900",
                evidence_record_ids=("R1", "R2"),
            )
        )
        case.add_finding(
            make_finding(
                rule_id="rev_gl_vs_invoice",
                kind="matched",
                observed_a="1000",
                observed_b="1000",
                severity="low",
                risk_score="0.3",
                evidence_record_ids=("R3", "R4"),
            )
        )
        report = VerificationReport(run_id="confidence-test", rules=())
        result = ConfidenceScorer(required_evidence_count=4).score(case, report)
        self.assertTrue(0.0 <= result.score <= 1.0)
        self.assertEqual(
            set(result.components),
            {
                "source_quality",
                "reconciliation_result",
                "evidence_completeness",
                "rule_coverage",
                "model_confidence",
            },
        )
        self.assertEqual(case.confidence_score, result.score)
        self.assertEqual(case.confidence_components, result.components)


if __name__ == "__main__":
    unittest.main()
