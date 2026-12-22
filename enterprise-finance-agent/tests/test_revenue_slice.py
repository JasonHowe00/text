import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from eastfin.benchmark import generate_revenue_benchmark
from eastfin.cli import _doctor, _replay, _run_demo
from eastfin.demo import run_demo


EXPECTED_CAUSES = {
    "duplicate_posting",
    "classification_error",
    "timing_difference",
    "invoice_contract_mismatch",
    "missing_incomplete_source",
    "revenue_overstatement",
}


class TestRevenueSlice(unittest.TestCase):
    def test_benchmark_seeds_six_expected_classes(self):
        dataset = generate_revenue_benchmark(seed=20261221)
        codes = {anomaly.expected_root_cause for anomaly in dataset.injected_anomalies}
        self.assertEqual(EXPECTED_CAUSES, codes)
        self.assertEqual(len({record.source_name for record in dataset.records}), 5)
        self.assertGreater(len(dataset.records), 0)

    def test_run_demo_payload_detects_all_classes(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            payload = run_demo(seed=20261221, data_dir=data_dir, keep_data=True)

            self.assertTrue(payload["run"]["audit_integrity"])
            expected = {anomaly["expected_root_cause"] for anomaly in payload["anomalies"]}
            detected = _attributed_causes(payload["cases"])
            self.assertTrue(EXPECTED_CAUSES.issubset(detected))
            self.assertTrue(expected.issubset(detected))
            self.assertEqual(len(list(data_dir.glob("*.csv"))), 5)
            self.assertGreater(payload["run"]["case_count"], 0)

    def test_doctor_is_ready(self):
        self.assertEqual(_doctor(SimpleNamespace()), 0)

    def test_cli_run_demo_writes_result_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            result_path = Path(tmp) / "result.json"
            status = _run_demo(
                SimpleNamespace(
                    seed=20261221,
                    data_dir=str(data_dir),
                    keep_data=True,
                    out=str(result_path),
                )
            )
            self.assertEqual(status, 0)
            self.assertTrue(result_path.exists())
            payload = json.loads(result_path.read_text(encoding="utf-8"))
            self.assertTrue(payload["run"]["audit_integrity"])
            self.assertEqual(len(list(data_dir.glob("*.csv"))), 5)

    def test_cli_replay_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            expected_path = Path(tmp) / "expected.json"
            replay_path = Path(tmp) / "replay.json"

            self.assertEqual(
                _run_demo(
                    SimpleNamespace(
                        seed=20261221,
                        data_dir=str(data_dir),
                        keep_data=True,
                        out=str(expected_path),
                    )
                ),
                0,
            )
            status = _replay(
                SimpleNamespace(
                    seed=20261221,
                    data_dir=str(data_dir),
                    expect=str(expected_path),
                    out=str(replay_path),
                )
            )
            self.assertEqual(status, 0)
            payload = json.loads(replay_path.read_text(encoding="utf-8"))
            self.assertIs(payload["run"]["deterministic_replay"], True)

    def test_cli_replay_detects_tampered_expected(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            expected_path = Path(tmp) / "expected.json"
            replay_path = Path(tmp) / "replay.json"

            self.assertEqual(
                _run_demo(
                    SimpleNamespace(
                        seed=20261221,
                        data_dir=str(data_dir),
                        keep_data=True,
                        out=str(expected_path),
                    )
                ),
                0,
            )
            tampered = json.loads(expected_path.read_text(encoding="utf-8"))
            tampered["schema_version"] = "tampered"
            expected_path.write_text(json.dumps(tampered), encoding="utf-8")

            status = _replay(
                SimpleNamespace(
                    seed=20261221,
                    data_dir=str(data_dir),
                    expect=str(expected_path),
                    out=str(replay_path),
                )
            )
            self.assertNotEqual(status, 0)
            payload = json.loads(replay_path.read_text(encoding="utf-8"))
            self.assertIs(payload["run"]["deterministic_replay"], False)


def _attributed_causes(cases):
    detected: set[str] = set()
    for case in cases:
        if case["primary_root_cause"]:
            detected.add(case["primary_root_cause"])
        detected.update(case["contributing_causes"])
    return detected


if __name__ == "__main__":
    unittest.main()
