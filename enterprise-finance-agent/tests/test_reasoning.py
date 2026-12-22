import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from eastfin.benchmark import generate_revenue_benchmark
from eastfin.cli import _replay, _run_demo
from eastfin.confidence import ConfidenceScorer
from eastfin.demo import default_rules, run_demo
from eastfin.reasoning.planning import PlanAndSolvePlanner
from eastfin.reasoning.root_cause import RootCauseAnalyzer
from eastfin.service.case_service import CaseService
from eastfin.verification import VerificationEngine


class TestReasoningLayer(unittest.TestCase):
    def _verified_cases(self, seed=20261221):
        dataset = generate_revenue_benchmark(seed=seed)
        rules = default_rules()
        report = VerificationEngine().run(
            dataset.records,
            rules,
            run_id=f"revenue-demo-{seed}",
        )
        service = CaseService()
        cases = service.group_cases(report)
        analyzer = RootCauseAnalyzer()
        scorer = ConfidenceScorer()
        service.apply_root_causes(cases, analyzer)
        service.apply_confidence(cases, report, scorer)
        return cases, report, service, analyzer, scorer

    def test_plan_is_deterministic_and_pins_case_identity(self):
        cases, report, _, _, _ = self._verified_cases()
        planner = PlanAndSolvePlanner()
        first = planner.plan(cases, report).to_dict()
        second = planner.plan(cases, report).to_dict()
        self.assertEqual(first, second)
        self.assertEqual(first["strategy"], "plan_and_solve")
        self.assertTrue(any("case-" in step["step_id"] for step in first["steps"]))
        scopes = {step["step_id"] for step in first["steps"]}
        self.assertTrue(scopes.isdisjoint({""}))

    def test_react_trace_reaches_conclusion_with_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = run_demo(
                seed=20261221,
                data_dir=Path(tmp) / "data",
                keep_data=True,
                reasoning=True,
            )
        reasoning = payload["reasoning"]
        traces = reasoning["react"]["traces"]
        self.assertGreater(len(traces), 0)
        for trace in traces:
            tools = [step["action"]["tool"] for step in trace["steps"]]
            self.assertIn("case_facts", tools)
            self.assertIn("findings", tools)
            self.assertIn("sources", tools)
            self.assertIn("audit", tools)
            self.assertEqual(tools[-1], "conclude")
            self.assertIn("primary_root_cause", trace["final_structure"])
            self.assertGreaterEqual(trace["final_structure"]["evidence_record_count"], 0)
            self.assertIn("recommendation", trace["final_structure"])

    def test_reflection_supports_demo_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload = run_demo(
                seed=20261221,
                data_dir=Path(tmp) / "data",
                keep_data=True,
                reasoning=True,
            )
        reflection = payload["reasoning"]["reflection"]
        self.assertTrue(reflection["aggregate_supported"])
        self.assertGreater(len(reflection["case_reflections"]), 0)
        for case_reflection in reflection["case_reflections"]:
            self.assertTrue(case_reflection["supported"])
            self.assertIn(
                case_reflection["confidence_assessment"],
                {"high", "medium", "low", "needs_review"},
            )
            self.assertEqual(case_reflection["gaps"], [])
            for point in case_reflection["points"]:
                if point["required"]:
                    self.assertTrue(point["supported"])

    def test_reasoning_payload_is_deterministic_and_replayable(self):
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
                        reasoning=True,
                        out=str(expected_path),
                    )
                ),
                0,
            )
            expected = json.loads(expected_path.read_text(encoding="utf-8"))
            self.assertIsNotNone(expected["reasoning"])

            self.assertEqual(
                _replay(
                    SimpleNamespace(
                        seed=20261221,
                        data_dir=str(data_dir),
                        expect=str(expected_path),
                        reasoning=True,
                        out=str(replay_path),
                    )
                ),
                0,
            )
            replayed = json.loads(replay_path.read_text(encoding="utf-8"))
            self.assertIs(replayed["run"]["deterministic_replay"], True)
            self.assertEqual(replayed["reasoning"], expected["reasoning"])


if __name__ == "__main__":
    unittest.main()
