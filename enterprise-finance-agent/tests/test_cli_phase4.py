import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from eastfin.cli import _cache_run, _eval_dataset, _fault_regression, build_parser
class TestCliPhase4(unittest.TestCase):
    def test_parser_exposes_all_phase4_commands(self):
        parser = build_parser()
        extras = {"doctor": [], "run-demo": [], "replay": ["--data-dir", "x"], "benchmark": [], "case-flow": [], "harden": [], "case-gate": [], "cache-run": [], "eval-dataset": [], "fault-regression": []}
        for command, args in extras.items():
            parsed = parser.parse_args([command] + args)
            self.assertTrue(callable(getattr(parsed, "handler", None)))
            self.assertEqual(parsed.command, command)
    def test_cache_run_first_fresh_then_all_hit(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            first_out = Path(tmp) / "first.json"
            second_out = Path(tmp) / "second.json"
            args = lambda out: SimpleNamespace(seed=20261221, data_dir=str(data_dir), keep_data=True, reasoning=True, cache_db=str(Path(tmp) / "cache.sqlite"), out=str(out))
            self.assertEqual(_cache_run(args(first_out)), 0)
            first = json.loads(first_out.read_text(encoding="utf-8"))
            self.assertTrue(first["first_run_fresh"])
            self.assertFalse(first["subsequent_run_all_hit"])
            self.assertEqual(_cache_run(args(second_out)), 0)
            second = json.loads(second_out.read_text(encoding="utf-8"))
            self.assertFalse(second["first_run_fresh"])
            self.assertTrue(second["subsequent_run_all_hit"])
            self.assertTrue(all(item["hit"] for item in second["results"]))
    def test_eval_dataset_cli_writes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            out_dir = Path(tmp) / "eval"
            out = Path(tmp) / "summary.json"
            args = SimpleNamespace(seed=20261221, data_dir=str(data_dir), keep_data=True, dataset_name="eastfin-revenue-pilot", reasoning=True, hitl=True, out_dir=str(out_dir), out=str(out))
            self.assertEqual(_eval_dataset(args), 0)
            self.assertTrue((out_dir / "eastfin-revenue-pilot.json").exists())
            self.assertTrue((out_dir / "eastfin-revenue-pilot.jsonl").exists())
            self.assertTrue((out_dir / "manifest.json").exists())
            summary = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(summary["status"], "complete")
            self.assertGreater(summary["example_count"], 0)
    def test_fault_regression_cli_completes(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            out = Path(tmp) / "fault.json"
            args = SimpleNamespace(seed=20261221, data_dir=str(data_dir), keep_data=True, retries=2, out=str(out))
            self.assertEqual(_fault_regression(args), 0)
            payload = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(payload["status"], "complete")
            self.assertTrue(payload["aggregate_recovered"])
            self.assertEqual(len(payload["scenarios"]), 4)
            for scenario in payload["scenarios"]:
                self.assertTrue(scenario["recovered"])
                self.assertGreaterEqual(len(scenario["attempts"]), 1)
if __name__ == "__main__":
    unittest.main()
