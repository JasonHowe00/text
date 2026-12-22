import tempfile
import unittest
from pathlib import Path
from eastfin.runtime.fault_injection import FaultInjector, FaultRegressionRunner, InjectedFault
class TestFaultInjection(unittest.TestCase):
    def test_raises_once_then_recovers(self):
        injector = FaultInjector()
        injector.register("add", lambda value: value + 1)
        injector.inject("add", InjectedFault(fault_id="f1", target="add", exceptions=1, exc_type=ValueError, message="boom"))
        wrapped = injector.wrap("add")
        with self.assertRaises(ValueError):
            wrapped(1)
        self.assertEqual(wrapped(1), 2)
        report = injector.report("add")
        self.assertEqual(report["calls"], 2)
        self.assertEqual(report["raised"], 1)
        self.assertEqual(report["recovered_calls"], 1)
    def test_runner_retries_until_recovered(self):
        injector = FaultInjector()
        injector.register("probe", lambda: "ok")
        injector.inject("probe", InjectedFault(fault_id="f2", target="probe", exceptions=1, exc_type=RuntimeError, message="transient"))
        wrapped = injector.wrap("probe")
        runner = FaultRegressionRunner(retries=2)
        scenario = runner.run_scenario("retry_probe", wrapped, injector)
        self.assertTrue(scenario.recovered)
        self.assertEqual(len(scenario.attempts), 1)
        self.assertEqual(scenario.result, "ok")
        self.assertEqual(scenario.fault_report["total_raised"], 1)
        self.assertEqual(scenario.fault_report["total_recovered_calls"], 1)
    def test_regression_all_scenarios_recover(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp) / "data"
            runner = FaultRegressionRunner(retries=2)
            result = runner.run_regression(seed=20261221, data_dir=data_dir, keep_data=True)
            self.assertTrue(result["aggregate_recovered"])
            self.assertEqual(len(result["scenarios"]), 4)
            for scenario in result["scenarios"]:
                self.assertTrue(scenario["recovered"])
                self.assertGreaterEqual(len(scenario["attempts"]), 1)
                self.assertEqual(scenario["fault_report"]["total_raised"], 1)
if __name__ == "__main__":
    unittest.main()
