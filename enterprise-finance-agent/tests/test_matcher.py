from __future__ import annotations

import unittest
from decimal import Decimal

from support import make_record

from eastfin.verification.matcher import Matcher


class MatcherTests(unittest.TestCase):
    def test_exact_pair_matches(self):
        a = make_record(record_id="A1", amount="1000")
        b = make_record(record_id="B1", source_name="invoicing", amount="1000")
        outcomes = Matcher.pairwise([a], [b], ("entity", "period", "segment"))
        self.assertEqual(len(outcomes), 1)
        self.assertTrue(outcomes[0].matched)
        self.assertEqual(outcomes[0].difference, Decimal("0"))

    def test_amount_mismatch_is_reported(self):
        a = make_record(record_id="A1", amount="1000")
        b = make_record(record_id="B1", source_name="invoicing", amount="900")
        outcome = Matcher.pairwise([a], [b], ("entity", "period", "segment"))[0]
        self.assertFalse(outcome.matched)
        self.assertEqual(outcome.difference, Decimal("100"))

    def test_missing_side_is_named(self):
        a = make_record(record_id="A1", amount="1000")
        outcome = Matcher.pairwise([a], [], ("entity", "period", "segment"))[0]
        self.assertEqual(outcome.missing_side, "b")

    def test_duplicate_groups_are_detected(self):
        first = make_record(record_id="A1", amount="1000")
        second = make_record(record_id="A2", amount="1000")
        groups = Matcher.duplicate_groups(
            [first, second], ("entity", "period", "segment", "document_id")
        )
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0]), 2)


if __name__ == "__main__":
    unittest.main()
