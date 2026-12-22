from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from eastfin.hardening import run_hardening


class HardeningTests(unittest.TestCase):
    def test_hardening_routes_alerts_and_calibrates(self):
        with tempfile.TemporaryDirectory() as tmp:
            im_alerts = Path(tmp) / "im" / "alerts.jsonl"
            result = run_hardening(
                seed=20261221,
                data_dir=None,
                keep_data=False,
                thresholds=(0.0, 0.5, 0.8),
                im_alerts_path=im_alerts,
            )
            self.assertTrue(result["run"]["audit_integrity"])
            self.assertGreater(len(result["routing"]), 0)
            self.assertTrue(any(
                decision["im_alert"] for decision in result["routing"]
            ))
            self.assertGreater(len(result["im_alerts"]), 0)
            self.assertEqual(
                result["calibration"]["recommended_go_no_go"],
                "go",
            )
            self.assertGreaterEqual(
                len(result["calibration"]["rows"]),
                3,
            )
            self.assertIn(
                "revenue",
                result["metric_registry"]["formula_versions"],
            )
            self.assertTrue(im_alerts.exists())


if __name__ == "__main__":
    unittest.main()
