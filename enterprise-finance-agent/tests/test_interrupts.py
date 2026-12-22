import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from eastfin.cli import _case_gate
from eastfin.demo import run_demo
from eastfin.runtime.interrupts import InterruptStore, ReviewDecisionName


def _prepare(tmp):
    data_dir = Path(tmp) / "data"
    payload = run_demo(seed=20261221, data_dir=data_dir, keep_data=True)
    case = next(item for item in payload["cases"] if item["high_risk"])
    return data_dir, str(case["case_id"])


def _gate_args(data_dir, case_id, *, role="", decision="", reason="", open_only=False, out=""):
    return SimpleNamespace(
        seed=20261221,
        data_dir=str(data_dir),
        keep_data=True,
        case_id=case_id,
        entity="",
        period="",
        segment="",
        open=open_only,
        role=role,
        decision=decision,
        reason=reason,
        interrupt_db="",
        out=out,
    )


class TestReviewInterrupts(unittest.TestCase):
    def test_open_gate_is_persisted_and_requires_reviewer(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, case_id = _prepare(tmp)
            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True)),
                0,
            )
            store = InterruptStore(data_dir / "review_interrupts.sqlite")
            interrupt = store.get_open(case_id=case_id, gate="case_reviewed")
            self.assertIsNotNone(interrupt)
            self.assertEqual(interrupt.required_role, "reviewer")
            self.assertEqual(interrupt.status.value, "open")
            store.close()

    def test_auditor_cannot_decide_review_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, case_id = _prepare(tmp)
            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True)),
                0,
            )
            self.assertEqual(
                _case_gate(
                    _gate_args(
                        data_dir,
                        case_id,
                        role="auditor",
                        decision="approve",
                        reason="auditor must stay read-only",
                    )
                ),
                1,
            )
            store = InterruptStore(data_dir / "review_interrupts.sqlite")
            interrupt = store.get_open(case_id=case_id, gate="case_reviewed")
            self.assertIsNotNone(interrupt)
            self.assertEqual(interrupt.status.value, "open")
            self.assertIsNone(interrupt.decision)
            store.close()

    def test_approve_review_then_approval_gate_then_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, case_id = _prepare(tmp)
            results = Path(tmp) / "results"
            results.mkdir()
            open_review = results / "open-review.json"
            approve_review = results / "approve-review.json"
            open_approval = results / "open-approval.json"
            approve_approval = results / "approve-approval.json"

            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True, out=str(open_review))),
                0,
            )
            self.assertEqual(
                _case_gate(
                    _gate_args(
                        data_dir,
                        case_id,
                        role="reviewer",
                        decision="approve",
                        reason="evidence chain supports the conclusion",
                        out=str(approve_review),
                    )
                ),
                0,
            )
            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True, out=str(open_approval))),
                0,
            )
            self.assertEqual(
                _case_gate(
                    _gate_args(
                        data_dir,
                        case_id,
                        role="approver",
                        decision="approve",
                        reason="approved under segregation of duties",
                        out=str(approve_approval),
                    )
                ),
                0,
            )

            store = InterruptStore(data_dir / "review_interrupts.sqlite")
            self.assertTrue(store.has_resolved_decision(
                case_id,
                "case_reviewed",
                ReviewDecisionName.APPROVE,
            ))
            self.assertTrue(store.has_resolved_decision(
                case_id,
                "case_approved",
                ReviewDecisionName.APPROVE,
            ))
            self.assertIsNone(store.get_open(case_id=case_id, gate="case_approved"))
            store.close()

            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True)),
                1,
            )

    def test_send_back_returns_case_to_investigating_and_allows_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir, case_id = _prepare(tmp)
            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True)),
                0,
            )
            self.assertEqual(
                _case_gate(
                    _gate_args(
                        data_dir,
                        case_id,
                        role="reviewer",
                        decision="send_back",
                        reason="segment reclassification needed",
                    )
                ),
                0,
            )
            store = InterruptStore(data_dir / "review_interrupts.sqlite")
            self.assertTrue(store.has_resolved_decision(
                case_id,
                "case_reviewed",
                ReviewDecisionName.SEND_BACK,
            ))
            store.close()
            self.assertEqual(
                _case_gate(_gate_args(data_dir, case_id, open_only=True)),
                0,
            )


if __name__ == "__main__":
    unittest.main()
