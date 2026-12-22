import threading
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping
def _new_id(prefix): return f"{prefix}-{uuid.uuid4().hex}"
@dataclass(frozen=True, slots=True)
class InjectedFault:
    fault_id: str
    target: str
    exceptions: int = 1
    exc_type: type = RuntimeError
    message: str = "injected failure"
    def to_dict(self):
        return {"fault_id": self.fault_id, "target": self.target, "exceptions": self.exceptions, "exc_type": self.exc_type.__name__, "message": self.message}
class FaultInjector:
    def __init__(self):
        self._targets = {}
        self._faults = {}
        self._calls = {}
        self._raised = {}
        self._lock = threading.Lock()
    def register(self, target, fn):
        self._targets[target] = fn
        return self
    def inject(self, target, fault):
        with self._lock:
            self._faults.setdefault(target, []).append(fault)
            self._calls.setdefault(target, 0)
            self._raised.setdefault(target, 0)
        return self
    def wrap(self, target):
        original = self._targets[target]
        faults = list(self._faults.get(target, []))
        def wrapped(*args, **kwargs):
            with self._lock:
                self._calls[target] = self._calls.get(target, 0) + 1
                call_no = self._calls[target]
                raised = self._raised.get(target, 0)
                active = None
                for fault in faults:
                    if call_no <= fault.exceptions and raised < fault.exceptions:
                        active = fault
                        break
                if active is not None:
                    self._raised[target] = raised + 1
                    raise active.exc_type(active.message)
            return original(*args, **kwargs)
        return wrapped
    def report(self, target=None):
        with self._lock:
            targets = [target] if target else sorted(self._calls)
            report = []
            for item in targets:
                calls = self._calls.get(item, 0)
                raised = self._raised.get(item, 0)
                report.append({"target": item, "calls": calls, "raised": raised, "recovered_calls": calls - raised, "faults": [fault.to_dict() for fault in self._faults.get(item, [])]})
        payload = {"targets": report, "total_calls": sum(item["calls"] for item in report), "total_raised": sum(item["raised"] for item in report), "total_recovered_calls": sum(item["recovered_calls"] for item in report)}
        if len(report) == 1:
            row = report[0]
            payload.update({"target": row["target"], "calls": row["calls"], "raised": row["raised"], "recovered_calls": row["recovered_calls"], "faults": row["faults"]})
        return payload
@dataclass(frozen=True, slots=True)
class FaultScenario:
    name: str
    recovered: bool
    attempts: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)
    last_error: str | None = None
    fault_report: Mapping[str, Any] = field(default_factory=dict)
    result: Any = None
    def to_dict(self):
        return {"name": self.name, "recovered": self.recovered, "attempts": [dict(item) for item in self.attempts], "last_error": self.last_error, "fault_report": dict(self.fault_report), "result": self.result}
class FaultRegressionRunner:
    def __init__(self, retries=2): self._retries = retries
    def run_scenario(self, name, fn, injector):
        attempts = []
        last_error = None
        result = None
        for attempt in range(self._retries + 1):
            try:
                result = fn()
                if isinstance(result, int) and not isinstance(result, bool) and result != 0:
                    raise RuntimeError(f"scenario returned {result}")
                return FaultScenario(name=name, recovered=True, attempts=tuple(attempts), fault_report=injector.report(), result=result)
            except BaseException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                attempts.append({"attempt": attempt + 1, "error_type": type(exc).__name__, "error": str(exc)})
        return FaultScenario(name=name, recovered=False, attempts=tuple(attempts), last_error=last_error, fault_report=injector.report(), result=None)
    def run_regression(self, seed=20261221, data_dir=None, keep_data=False):
        scenarios = [_scenario_adapter(self, seed, data_dir, keep_data), _scenario_engine(self, seed, data_dir, keep_data), _scenario_audit(self, seed, data_dir, keep_data), _scenario_interrupt(self, seed, data_dir, keep_data)]
        return {"status": "complete", "fault_regression": "complete", "seed": seed, "scenarios": [scenario.to_dict() for scenario in scenarios], "aggregate_recovered": all(scenario.recovered for scenario in scenarios)}
def _scenario_adapter(runner, seed, data_dir, keep_data):
    import eastfin.demo as demo_module
    injector = FaultInjector()
    original = demo_module.load_source_records
    injector.register("adapter.load", original)
    injector.inject("adapter.load", InjectedFault(fault_id="adapter-load-fault", target="adapter.load", exceptions=1, exc_type=ValueError, message="adapter load injection"))
    demo_module.load_source_records = injector.wrap("adapter.load")
    def run():
        payload = demo_module.run_demo(seed=seed, data_dir=data_dir, keep_data=keep_data, reasoning=True)
        return 0 if payload["run"]["audit_integrity"] else 1
    try:
        return runner.run_scenario("adapter_load_recovers", run, injector)
    finally:
        demo_module.load_source_records = original
def _scenario_engine(runner, seed, data_dir, keep_data):
    from eastfin.verification.engine import VerificationEngine
    injector = FaultInjector()
    original = VerificationEngine.run
    injector.register("engine.run", original)
    injector.inject("engine.run", InjectedFault(fault_id="engine-fault", target="engine.run", exceptions=1, exc_type=RuntimeError, message="engine injection"))
    VerificationEngine.run = injector.wrap("engine.run")
    def run():
        payload = demo_run(seed=seed, data_dir=data_dir, keep_data=keep_data, reasoning=True)
        return 0 if payload["run"]["audit_integrity"] else 1
    try:
        return runner.run_scenario("engine_recovers", run, injector)
    finally:
        VerificationEngine.run = original
def _scenario_audit(runner, seed, data_dir, keep_data):
    from eastfin.audit.audit_trail import AuditTrail
    injector = FaultInjector()
    original = AuditTrail.record
    injector.register("audit.record", original)
    injector.inject("audit.record", InjectedFault(fault_id="audit-record-fault", target="audit.record", exceptions=1, exc_type=ValueError, message="audit record injection"))
    AuditTrail.record = injector.wrap("audit.record")
    def run():
        payload = demo_run(seed=seed, data_dir=data_dir, keep_data=keep_data, reasoning=True)
        return 0 if payload["run"]["audit_integrity"] else 1
    try:
        return runner.run_scenario("audit_record_recovers", run, injector)
    finally:
        AuditTrail.record = original
def _scenario_interrupt(runner, seed, data_dir, keep_data):
    from eastfin.cli import _case_gate
    from eastfin.runtime.interrupts import InterruptStore
    from types import SimpleNamespace
    import tempfile
    from pathlib import Path
    injector = FaultInjector()
    original_decide = InterruptStore.decide
    injector.register("interrupt.decide", original_decide)
    injector.inject("interrupt.decide", InjectedFault(fault_id="interrupt-decide-fault", target="interrupt.decide", exceptions=1, exc_type=ValueError, message="interrupt decide injection"))
    InterruptStore.decide = injector.wrap("interrupt.decide")
    scratch = Path(tempfile.mkdtemp(prefix="eastfin-fault-ensure-"))
    data_dir = Path(data_dir) if data_dir else scratch / "data"
    case_id = ""
    def run():
        nonlocal case_id
        if not case_id:
            payload = demo_run(seed=seed, data_dir=data_dir, keep_data=True, reasoning=True)
            case_id = next(item["case_id"] for item in payload["cases"] if item["high_risk"])
        base = SimpleNamespace(seed=seed, data_dir=str(data_dir), keep_data=True, case_id=case_id, entity="", period="", segment="", interrupt_db="", out="")
        open_status = _case_gate(SimpleNamespace(**{**vars(base), "open": True, "role": "", "decision": "", "reason": ""}))
        if open_status != 0:
            raise RuntimeError("open interrupt failed")
        decide_status = _case_gate(SimpleNamespace(**{**vars(base), "open": False, "role": "reviewer", "decision": "approve", "reason": "fault regression approve"}))
        if decide_status != 0:
            raise RuntimeError("approve interrupt failed")
        return decide_status
    try:
        return runner.run_scenario("interrupt_decide_recovers", run, injector)
    finally:
        InterruptStore.decide = original_decide
        import shutil
        if data_dir == scratch / "data" and scratch.exists():
            shutil.rmtree(scratch, ignore_errors=True)
def demo_run(seed=20261221, data_dir=None, keep_data=False, reasoning=True):
    from eastfin.demo import run_demo as _run_demo
    return _run_demo(seed=seed, data_dir=data_dir, keep_data=keep_data, reasoning=reasoning)
