from __future__ import annotations

import shutil
import tempfile
import unittest

from eastfin.demo import run_demo


def _fingerprint(payload):
    cases = sorted(
        payload["cases"],
        key=lambda item: (item["entity"], item["period"], item["segment"], item["metric"]),
    )
    return {
        "raw_snapshot_hash": payload["run"]["raw_snapshot_hash"],
        "source_record_count": payload["run"]["source_record_count"],
        "injected_anomaly_count": payload["run"]["injected_anomaly_count"],
        "cases": [
            (
                case["entity"],
                case["period"],
                case["segment"],
                case["status"],
                case["anomalous"],
                case["high_risk"],
                case["primary_root_cause"],
                tuple(case["contributing_causes"]),
                case["confidence_score"],
            )
            for case in cases
        ],
    }


class DemoTests(unittest.TestCase):
    def test_demo_is_deterministic_and_replayable(self):
        scratch = tempfile.mkdtemp(prefix="eastfin-test-")
        try:
            first = run_demo(seed=20261221, data_dir=scratch, keep_data=True)
            second = run_demo(seed=20261221, data_dir=scratch, keep_data=True)
            self.assertTrue(first["run"]["audit_integrity"])
            self.assertEqual(first["run"]["injected_anomaly_count"], 6)
            self.assertGreaterEqual(first["run"]["case_count"], 6)
            self.assertEqual(_fingerprint(first), _fingerprint(second))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
