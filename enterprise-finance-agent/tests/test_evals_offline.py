from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eastfin.evals import (
    EvalPoint,
    EvalRecord,
    EvalRecorder,
    EvalStatus,
    EvalSummary,
    run_offline_evals,
)


class OfflineEvalsTests(unittest.TestCase):
    def test_offline_evals_are_go_and_persist_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            records_path = tmp_path / "eval-records.jsonl"
            im_path = tmp_path / "im" / "alerts.jsonl"
            out_path = tmp_path / "offline-evals.json"
            result = run_offline_evals(
                seed=20261221,
                data_dir=None,
                keep_data=False,
                eval_records_path=records_path,
                im_alerts_path=im_path,
                out_path=out_path,
            )
            self.assertEqual(result["summary"]["go_no_go"], "go")
            self.assertTrue(result["summary"]["required_passed"])
            self.assertGreaterEqual(result["summary"]["total"], 9)
            self.assertEqual(result["summary"]["unavailable"], 1)
            self.assertEqual(
                result["points"][-1]["status"],
                EvalStatus.UNAVAILABLE.value,
            )
            self.assertTrue(out_path.exists())
            self.assertTrue(records_path.exists())
            records = EvalRecorder(records_path).read()
            self.assertGreaterEqual(len(records), 9)

    def test_offline_evals_replay_records_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "records.jsonl"
            recorder = EvalRecorder(path)
            recorder.record(
                run_id="run-1",
                kind="eval_point",
                scope="doctor",
                payload={"status": EvalStatus.PASS.value},
            )
            records = recorder.read()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].payload["status"], EvalStatus.PASS.value)

    def test_offline_evals_marks_ocr_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_offline_evals(
                seed=20261221,
                data_dir=None,
                keep_data=False,
                eval_records_path=Path(tmp) / "records.jsonl",
                im_alerts_path=Path(tmp) / "im" / "alerts.jsonl",
            )
            points = {
                point["key"]: point for point in result["points"]
            }
            ocr = points["evidence_ocr"]
            self.assertEqual(ocr["status"], EvalStatus.UNAVAILABLE.value)
            self.assertFalse(ocr["required"])
            self.assertIn("unavailable", ocr["detail"])

    def test_offline_evals_pdf_evidence_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_offline_evals(
                seed=20261221,
                data_dir=None,
                keep_data=False,
                eval_records_path=Path(tmp) / "records.jsonl",
                im_alerts_path=Path(tmp) / "im" / "alerts.jsonl",
            )
            points = {
                point["key"]: point for point in result["points"]
            }
            self.assertEqual(
                points["evidence_pdf"]["status"],
                EvalStatus.PASS.value,
            )


if __name__ == "__main__":
    unittest.main()
