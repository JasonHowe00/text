from __future__ import annotations

import unittest

from eastfin.model.cases import Case, CaseLifecycle, CaseStatus, LifecycleError


class CaseLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.case = Case(
            metric="revenue",
            entity="POWERCO_NORTH",
            period="2026-12-01",
            segment="power",
            owner_role="investigator",
        )

    def test_full_approved_path(self):
        self._walk_to_reviewed()
        CaseLifecycle.transition(self.case, CaseStatus.APPROVED, "approver")
        self.assertEqual(self.case.status, CaseStatus.APPROVED)
        self.assertEqual(self.case.approved_by, "approver")

    def test_reviewer_cannot_approve_own_review(self):
        self._walk_to_reviewed()
        with self.assertRaises(LifecycleError):
            CaseLifecycle.transition(self.case, CaseStatus.APPROVED, "reviewer")

    def test_auditor_is_read_only(self):
        with self.assertRaises(LifecycleError):
            CaseLifecycle.transition(self.case, CaseStatus.INVESTIGATING, "auditor")

    def test_self_approval_is_blocked(self):
        self._walk_to_reviewed()
        with self.assertRaises(LifecycleError):
            CaseLifecycle.transition(self.case, CaseStatus.APPROVED, "investigator")

    def _walk_to_reviewed(self):
        CaseLifecycle.transition(self.case, CaseStatus.INVESTIGATING, "investigator")
        CaseLifecycle.transition(self.case, CaseStatus.PROPOSED, "investigator")
        CaseLifecycle.transition(self.case, CaseStatus.REVIEWED, "reviewer")


if __name__ == "__main__":
    unittest.main()
