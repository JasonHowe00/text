import argparse
import json
import os
from pathlib import Path
from typing import Any
from eastfin import __version__
from eastfin.benchmark.evaluate import evaluate_benchmark
from eastfin.calibration.calibrator import DEFAULT_THRESHOLDS
from eastfin.confidence.scorer import ConfidenceScorer
from eastfin.demo import _case_flow_trace, default_rules, restore_cases_from_payload, run_demo, write_json
from eastfin.evaluation.datasets import build_revenue_eval_dataset, write_dataset
from eastfin.hardening import run_hardening
from eastfin.model.cases import Case, CaseLifecycle, CaseStatus
from eastfin.reasoning.root_cause import RootCauseAnalyzer
from eastfin.runtime.cache import SemanticCache, SemanticCacheService, SemanticKey
from eastfin.runtime.fault_injection import FaultInjector, FaultRegressionRunner, InjectedFault
from eastfin.runtime.interrupts import InterruptStore, ReviewDecision, ReviewDecisionName, ReviewGate
from eastfin.runtime.risk_router import RiskRouter
from eastfin.service.case_service import CaseService
from eastfin.verification.engine import VerificationEngine, VerificationFinding, VerificationReport
def build_parser():
    parser = argparse.ArgumentParser(description="EAST-FIN verification agent CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)
    doctor = subparsers.add_parser("doctor", help="Read-only readiness check")
    doctor.set_defaults(handler=_doctor)
    run = subparsers.add_parser("run-demo", help="Run the revenue verification demo")
    run.add_argument("--seed", type=int, default=20261221)
    run.add_argument("--data-dir", type=str, default="")
    run.add_argument("--keep-data", action="store_true")
    run.add_argument("--reasoning", action="store_true")
    run.add_argument("--out", type=str, default="")
    run.set_defaults(reasoning=False, handler=_run_demo)
    replay = subparsers.add_parser("replay", help="Deterministic replay of a verified run")
    replay.add_argument("--seed", type=int, default=20261221)
    replay.add_argument("--data-dir", type=str, required=True)
    replay.add_argument("--keep-data", action="store_true")
    replay.add_argument("--reasoning", action="store_true")
    replay.add_argument("--expect", type=str, default="")
    replay.add_argument("--out", type=str, default="")
    replay.set_defaults(reasoning=False, handler=_replay)
    benchmark = subparsers.add_parser("benchmark", help="Run the six-class acceptance gate")
    benchmark.add_argument("--seed", type=int, default=20261221)
    benchmark.add_argument("--data-dir", type=str, default="")
    benchmark.add_argument("--keep-data", action="store_true")
    benchmark.add_argument("--out", type=str, default="")
    benchmark.set_defaults(handler=_benchmark)
    case_flow = subparsers.add_parser("case-flow", help="Drive a high-risk case through review and approval")
    case_flow.add_argument("--seed", type=int, default=20261221)
    case_flow.add_argument("--data-dir", type=str, default="")
    case_flow.add_argument("--keep-data", action="store_true")
    case_flow.add_argument("--entity", type=str, default="")
    case_flow.add_argument("--period", type=str, default="")
    case_flow.add_argument("--segment", type=str, default="")
    case_flow.add_argument("--out", type=str, default="")
    case_flow.set_defaults(handler=_case_flow)
    case_gate = subparsers.add_parser("case-gate", help="Open or resolve a human-in-the-loop review interrupt")
    case_gate.add_argument("--seed", type=int, default=20261221)
    case_gate.add_argument("--data-dir", type=str, default="")
    case_gate.add_argument("--keep-data", action="store_true")
    case_gate.add_argument("--case-id", type=str, default="")
    case_gate.add_argument("--entity", type=str, default="")
    case_gate.add_argument("--period", type=str, default="")
    case_gate.add_argument("--segment", type=str, default="")
    case_gate.add_argument("--open", action="store_true")
    case_gate.add_argument("--role", type=str, default="")
    case_gate.add_argument("--decision", type=str, default="", choices=("approve", "reject", "send_back"))
    case_gate.add_argument("--reason", type=str, default="")
    case_gate.add_argument("--interrupt-db", type=str, default="")
    case_gate.add_argument("--out", type=str, default="")
    case_gate.set_defaults(handler=_case_gate)
    cache_run = subparsers.add_parser("cache-run", help="Demonstrate semantic caching across repeated deterministic runs")
    cache_run.add_argument("--seed", type=int, default=20261221)
    cache_run.add_argument("--data-dir", type=str, default="")
    cache_run.add_argument("--keep-data", action="store_true")
    cache_run.add_argument("--reasoning", action="store_true")
    cache_run.add_argument("--cache-db", type=str, default="")
    cache_run.add_argument("--out", type=str, default="")
    cache_run.set_defaults(reasoning=True, handler=_cache_run)
    eval_dataset = subparsers.add_parser("eval-dataset", help="Build a LangSmith-ready evaluation dataset")
    eval_dataset.add_argument("--seed", type=int, default=20261221)
    eval_dataset.add_argument("--data-dir", type=str, default="")
    eval_dataset.add_argument("--keep-data", action="store_true")
    eval_dataset.add_argument("--dataset-name", type=str, default="eastfin-revenue-pilot")
    eval_dataset.add_argument("--reasoning", action="store_true")
    eval_dataset.add_argument("--hitl", action="store_true")
    eval_dataset.add_argument("--out-dir", type=str, default="")
    eval_dataset.add_argument("--out", type=str, default="")
    eval_dataset.set_defaults(reasoning=True, hitl=True, handler=_eval_dataset)
    fault_reg = subparsers.add_parser("fault-regression", help="Run fault-injection regression scenarios across adapter, engine, audit, and interrupt seams")
    fault_reg.add_argument("--seed", type=int, default=20261221)
    fault_reg.add_argument("--data-dir", type=str, default="")
    fault_reg.add_argument("--keep-data", action="store_true")
    fault_reg.add_argument("--retries", type=int, default=2)
    fault_reg.add_argument("--out", type=str, default="")
    fault_reg.set_defaults(handler=_fault_regression)
    deploy = subparsers.add_parser("deploy-langsmith", help="Deploy the revenue verification agent to LangSmith")
    deploy.add_argument("--seed", type=int, default=20261221)
    deploy.add_argument("--data-dir", type=str, default="")
    deploy.add_argument("--keep-data", action="store_true")
    deploy.add_argument("--reasoning", action="store_true")
    deploy.add_argument("--hitl", action="store_true")
    deploy.add_argument("--dataset-name", type=str, default="eastfin-revenue-pilot")
    deploy.add_argument("--org-id", type=str, default="d31ee2ba-9942-42a7-8adc-cd9ede84a306")
    deploy.add_argument("--endpoint", type=str, default="")
    deploy.add_argument("--api-key-env", type=str, default="LANGSMITH_API_KEY")
    deploy.add_argument("--project-name", type=str, default="")
    deploy.add_argument("--split", type=str, default="")
    deploy.add_argument("--out", type=str, default="")
    deploy.set_defaults(reasoning=True, hitl=True, handler=_deploy_langsmith)
    harden = subparsers.add_parser("harden", help="Run risk routing, IM alerts, calibration, and the gate")
    harden.add_argument("--seed", type=int, default=20261221)
    harden.add_argument("--data-dir", type=str, default="")
    harden.add_argument("--keep-data", action="store_true")
    harden.add_argument("--out", type=str, default="")
    harden.add_argument("--im-alerts", type=str, default="")
    harden.add_argument("--thresholds", type=str, default="")
    harden.add_argument("--risk-policy", type=str, default="")
    harden.add_argument("--metric-config", type=str, default="")
    harden.set_defaults(handler=_harden)
    return parser
def main():
    args = build_parser().parse_args()
    handlers = {
        "doctor": _doctor,
        "run-demo": _run_demo,
        "replay": _replay,
        "benchmark": _benchmark,
        "case-flow": _case_flow,
        "harden": _harden,
        "case-gate": _case_gate,
        "cache-run": _cache_run,
        "eval-dataset": _eval_dataset,
        "fault-regression": _fault_regression,
        "deploy-langsmith": _deploy_langsmith,
    }
    return handlers[args.command](args)
def _doctor(args):
    rules = default_rules()
    payload = {
        "status": "ready",
        "version": __version__,
        "command": "doctor",
        "checks": {
            "package_importable": True,
            "rules_loaded": len(rules),
            "enabled_rules": len([rule for rule in rules if rule.enabled]),
            "source_mappings_available": True,
        },
    }
    return _emit(payload, getattr(args, "out", ""))
def _run_demo(args):
    data_dir = args.data_dir or None
    payload = run_demo(
        seed=args.seed,
        data_dir=data_dir,
        keep_data=args.keep_data,
        reasoning=getattr(args, "reasoning", False),
    )
    return _emit(payload, args.out)
def _replay(args):
    payload = run_demo(
        seed=args.seed,
        data_dir=Path(args.data_dir),
        keep_data=True,
        reasoning=getattr(args, "reasoning", False),
    )
    expected = None
    if args.expect:
        expected = json.loads(Path(args.expect).read_text(encoding="utf-8"))
    matches = _fingerprint(payload) == _fingerprint(expected) if expected else True
    payload["run"]["deterministic_replay"] = matches
    status = _emit(payload, args.out)
    return status if matches else 2
def _benchmark(args):
    try:
        payload = _benchmark_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "benchmark": "failed"}
        _emit(response, getattr(args, "out", ""))
        return 1
    return _emit(payload, getattr(args, "out", ""))
def _benchmark_payload(args):
    payload = run_demo(
        seed=args.seed,
        data_dir=args.data_dir or None,
        keep_data=args.keep_data,
        reasoning=False,
    )
    payload["benchmark"] = evaluate_benchmark(payload)
    return payload
def _case_flow(args):
    try:
        payload = _case_flow_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "case_flow": "failed"}
        _emit(response, getattr(args, "out", ""))
        return 1
    return _emit(payload, getattr(args, "out", ""))
def _case_flow_payload(args):
    return run_demo(
        seed=args.seed,
        data_dir=args.data_dir or None,
        keep_data=args.keep_data,
        case_flow=True,
        case_entity=args.entity or None,
        case_period=args.period or None,
        case_segment=args.segment or None,
    )
def _harden(args):
    try:
        payload = _harden_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "harden": "failed"}
        _emit(response, getattr(args, "out", ""))
        return 1
    return _emit(payload, getattr(args, "out", ""))
def _harden_payload(args):
    return run_hardening(
        seed=args.seed,
        data_dir=args.data_dir or None,
        keep_data=args.keep_data,
        thresholds=_parse_thresholds(getattr(args, "thresholds", "")),
        im_alerts_path=args.im_alerts or None,
        risk_policy_path=args.risk_policy or None,
        metric_config_path=args.metric_config or None,
    )
def _parse_thresholds(value):
    if not value:
        return DEFAULT_THRESHOLDS
    parsed = []
    for item in str(value).split(","):
        item = item.strip()
        if item:
            parsed.append(float(item))
    return tuple(parsed)
def _case_gate(args):
    try:
        payload = _case_gate_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "case_id": getattr(args, "case_id", ""), "gate": ""}
        _emit(response, args.out)
        return 1
    return _emit(payload, args.out)
def _case_gate_payload(args):
    data_dir = Path(args.data_dir) if getattr(args, "data_dir", "") else None
    if data_dir is None:
        raise ValueError("case-gate requires --data-dir so review interrupts persist between commands.")
    demo_payload = run_demo(seed=args.seed, data_dir=data_dir, keep_data=True, reasoning=True)
    cases = restore_cases_from_payload(demo_payload)
    if getattr(args, "case_id", ""):
        matches = [case for case in cases if case.case_id == args.case_id]
    else:
        matches = [case for case in cases if (not getattr(args, "entity", "") or case.entity == args.entity) and (not getattr(args, "period", "") or case.period == args.period) and (not getattr(args, "segment", "") or case.segment == args.segment)]
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one case; found {len(matches)}.")
    case = matches[0]
    interrupt_db = getattr(args, "interrupt_db", "") or str(data_dir / "review_interrupts.sqlite")
    store = InterruptStore(interrupt_db)
    open_review = store.get_open(case_id=case.case_id, gate="case_reviewed")
    open_approval = store.get_open(case_id=case.case_id, gate="case_approved")
    approved_review = store.has_resolved_decision(case.case_id, "case_reviewed", ReviewDecisionName.APPROVE)
    approved_approval = store.has_resolved_decision(case.case_id, "case_approved", ReviewDecisionName.APPROVE)
    if approved_approval:
        raise ValueError(f"Case {case.case_id} is already fully approved; no open review gate.")
    if open_approval or approved_review or case.status == CaseStatus.REVIEWED:
        gate, required_role = "case_approved", "approver"
        case.status = CaseStatus.REVIEWED
        if not case.reviewed_by:
            case.reviewed_by = "reviewer"
    elif open_review or case.status in (CaseStatus.NEW, CaseStatus.PROPOSED, CaseStatus.INVESTIGATING):
        gate, required_role = "case_reviewed", "reviewer"
        if case.status == CaseStatus.NEW:
            CaseLifecycle.transition(case, CaseStatus.INVESTIGATING, "investigator")
        if case.status != CaseStatus.PROPOSED:
            CaseLifecycle.transition(case, CaseStatus.PROPOSED, "investigator")
    else:
        raise ValueError(f"No open review gate for case {case.case_id}; status={case.status.value}.")
    gate_manager = ReviewGate(store)
    try:
        if getattr(args, "open", False):
            interrupt = gate_manager.open(case, gate=gate, required_role=required_role, scope_key=case.replay_key)
            return {"status": "open", "case_id": case.case_id, "gate": gate, "required_role": required_role, "next_required_role": required_role, "open": True, "interrupt": interrupt.to_dict()}
        if not getattr(args, "decision", ""):
            raise ValueError("case-gate requires --decision when not using --open.")
        if not getattr(args, "role", ""):
            raise ValueError("case-gate requires --role for a decision.")
        decision_name = ReviewDecisionName(getattr(args, "decision", ""))
        decision = ReviewDecision(case_id=case.case_id, role=args.role, decision=decision_name, reason=getattr(args, "reason", ""))
        stage = gate_manager.decide(case, gate=gate, required_role=required_role, decision=decision)
        previous_status = case.status.value
        if decision_name == ReviewDecisionName.APPROVE:
            next_status = CaseStatus.REVIEWED if gate == "case_reviewed" else CaseStatus.APPROVED
            CaseLifecycle.transition(case, next_status, args.role)
        else:
            if gate == "case_reviewed":
                next_status = CaseStatus.INVESTIGATING
                transition_role = "investigator" if args.role == "reviewer" else args.role
            else:
                next_status = CaseStatus.PROPOSED
                transition_role = "reviewer" if args.role == "approver" else args.role
            CaseLifecycle.transition(case, next_status, transition_role)
        resolved = gate_manager.resolve(stage)
        return {"status": "resolved", "case_id": case.case_id, "gate": gate, "required_role": required_role, "previous_status": previous_status, "next_status": case.status.value, "role": args.role, "decision": decision_name.value, "decision_id": decision.decision_id, "reason": decision.reason, "resolved": resolved.resolved, "interrupt": resolved.interrupt.to_dict()}
    finally:
        store.close()
def _cache_run(args):
    try:
        payload = _cache_run_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "cache_run": "failed"}
        _emit(response, args.out)
        return 1
    return _emit(payload, args.out)
def _cache_run_payload(args):
    if not getattr(args, "data_dir", ""):
        raise ValueError("cache-run requires --data-dir so semantic caches persist.")
    data_dir = Path(args.data_dir)
    demo_payload = run_demo(
        seed=args.seed,
        data_dir=data_dir,
        keep_data=args.keep_data,
        reasoning=getattr(args, "reasoning", True),
    )
    run_id = demo_payload["run"]["run_id"]
    cases = restore_cases_from_payload(demo_payload)
    cache_path = getattr(args, "cache_db", "") or str(data_dir / "semantic_cache.sqlite")
    cache = SemanticCache(cache_path)
    service = SemanticCacheService(cache)
    results = []
    stats = None
    try:
        for case in sorted(cases, key=lambda item: item.case_id):
            key = SemanticKey(
                metric=case.metric,
                entity=case.entity,
                period=case.period,
                segment=case.segment,
                seed=args.seed,
                strategy="plan_and_solve_react_reflection",
            )
            semantic_key = key.to_key()
            summary = _case_summary(case, args.seed)
            expected_hash = SemanticCache.content_hash(summary)
            cached_payload, info = service.get_or_compute(
                semantic_key,
                expected_hash,
                run_id,
                lambda c=case, p=demo_payload: _case_cache_payload(c, p),
            )
            results.append(
                {
                    "case_id": case.case_id,
                    "semantic_key": semantic_key,
                    "expected_hash": expected_hash,
                    "hit": info["hit"],
                    "new": info["new"],
                }
            )
        stats = cache.stats()
    finally:
        cache.close()
    hits = sum(1 for item in results if item["hit"])
    fresh = sum(1 for item in results if item["new"])
    return {
        "status": "complete",
        "cache_run": "complete",
        "run_id": run_id,
        "seed": args.seed,
        "cache_db": cache_path,
        "stats": stats,
        "results": results,
        "first_run_fresh": fresh == len(results) and hits == 0,
        "subsequent_run_all_hit": hits == len(results) and fresh == 0,
    }
def _eval_dataset(args):
    try:
        payload = _eval_dataset_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "eval_dataset": "failed"}
        _emit(response, args.out)
        return 1
    return _emit(payload, args.out)
def _eval_dataset_payload(args):
    dataset = build_revenue_eval_dataset(
        seed=args.seed,
        data_dir=args.data_dir or None,
        dataset_name=args.dataset_name,
        include_reasoning=getattr(args, "reasoning", True),
        include_hitl=getattr(args, "hitl", True),
        keep_data=args.keep_data,
    )
    out_dir = args.out_dir or "artifacts/evaluation/langsmith"
    paths = write_dataset(dataset, out_dir)
    manifest = {
        "dataset_name": dataset["dataset_name"],
        "seed": dataset["seed"],
        "run_id": dataset["run_id"],
        "schema": dataset["schema"],
        "example_count": len(dataset["examples"]),
        "files": [paths["json"], paths["jsonl"], paths["manifest"]],
    }
    return {
        "status": "complete",
        "eval_dataset": manifest,
        "dataset_name": dataset["dataset_name"],
        "run_id": dataset["run_id"],
        "seed": dataset["seed"],
        "example_count": len(dataset["examples"]),
        "paths": paths,
        "manifest": manifest,
    }
def _fault_regression(args):
    try:
        payload = _fault_regression_payload(args)
    except BaseException as exc:
        response = {"status": "error", "error_type": type(exc).__name__, "error": str(exc), "fault_regression": "failed"}
        _emit(response, args.out)
        return 1
    return _emit(payload, args.out)
def _fault_regression_payload(args):
    if not getattr(args, "data_dir", ""):
        raise ValueError("fault-regression requires --data-dir so regression artifacts persist.")
    runner = FaultRegressionRunner(retries=getattr(args, "retries", 2))
    return runner.run_regression(
        seed=args.seed,
        data_dir=getattr(args, "data_dir", ""),
        keep_data=getattr(args, "keep_data", False),
    )
def _deploy_langsmith(args):
    try:
        payload = _deploy_langsmith_payload(args)
    except BaseException as exc:
        response = {
            "status": "error",
            "attempted": True,
            "error_type": type(exc).__name__,
            "error": str(exc),
            "org_id": getattr(args, "org_id", ""),
            "dataset_name": getattr(args, "dataset_name", "eastfin-revenue-pilot"),
            "endpoint": getattr(args, "endpoint", ""),
            "project_name": getattr(args, "project_name", ""),
            "split": getattr(args, "split", ""),
            "seed": getattr(args, "seed", 20261221),
        }
        _emit(response, getattr(args, "out", ""))
        return 1
    return _emit(payload, getattr(args, "out", ""))
def _deploy_langsmith_payload(args):
    from eastfin.deployment.langsmith import LangSmithDeployer
    deployer = LangSmithDeployer(
        org_id=getattr(args, "org_id", "") or "d31ee2ba-9942-42a7-8adc-cd9ede84a306",
        endpoint=getattr(args, "endpoint", "") or None,
        api_key=os.environ.get(getattr(args, "api_key_env", "LANGSMITH_API_KEY")) or os.environ.get("LANGCHAIN_API_KEY") or None,
    )
    return deployer.deploy(
        seed=getattr(args, "seed", 20261221),
        data_dir=getattr(args, "data_dir", "") or None,
        dataset_name=getattr(args, "dataset_name", "eastfin-revenue-pilot"),
        keep_data=bool(getattr(args, "keep_data", False)),
        project_name=getattr(args, "project_name", "") or None,
        split=getattr(args, "split", "") or None,
        include_reasoning=bool(getattr(args, "reasoning", True)),
        include_hitl=bool(getattr(args, "hitl", True)),
    )
def _case_summary(case, seed):
    return {"case_id": case.case_id, "metric": case.metric, "entity": case.entity, "period": case.period, "segment": case.segment, "status": case.status.value, "primary_root_cause": case.primary_root_cause, "contributing_causes": sorted(case.contributing_causes), "confidence_score": round(float(case.confidence_score), 4), "confidence_components": dict(case.confidence_components), "risk_score": round(float(case.risk_score), 4), "high_risk": case.high_risk, "seed": seed, "rules_version": "1.0", "mapping_version": "1.0", "strategy": "plan_and_solve_react_reflection"}
def _case_cache_payload(case, payload):
    return {"case_id": case.case_id, "status": case.status.value, "primary_root_cause": case.primary_root_cause, "contributing_causes": sorted(case.contributing_causes), "confidence_score": round(float(case.confidence_score), 4), "confidence_components": dict(case.confidence_components), "risk_score": round(float(case.risk_score), 4), "high_risk": case.high_risk, "audit_integrity": payload["run"]["audit_integrity"], "replay_key": case.replay_key, "finding_ids": sorted(finding.finding_id for finding in case.findings), "finding_kinds": sorted({finding.kind for finding in case.findings}), "evidence_record_count": len(case.evidence_record_ids), "evidence_ids": sorted(case.evidence_record_ids)}
def _emit(payload, out_path):
    if out_path:
        write_json(payload, out_path)
        print(f"Wrote result to {out_path}")
    else:
        print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True, default=str))
    return 0
def _fingerprint(payload):
    cases = sorted(
        payload.get("cases", []),
        key=lambda item: (
            item["entity"],
            item["period"],
            item["segment"],
            item["metric"],
        ),
    )
    return {
        "schema_version": payload.get("schema_version"),
        "raw_snapshot_hash": payload["run"]["raw_snapshot_hash"],
        "source_record_count": payload["run"]["source_record_count"],
        "injected_anomaly_count": payload["run"]["injected_anomaly_count"],
        "reasoning": payload.get("reasoning"),
        "anomalies": [
            (
                anomaly["anomaly_class"],
                anomaly["entity"],
                anomaly["period"],
                anomaly["segment"],
            )
            for anomaly in payload.get("anomalies", [])
        ],
        "cases": [
            {
                "identity": (
                    case["metric"],
                    case["entity"],
                    case["period"],
                    case["segment"],
                ),
                "status": case["status"],
                "anomalous": case["anomalous"],
                "high_risk": case["high_risk"],
                "risk_score": case["risk_score"],
                "primary_root_cause": case["primary_root_cause"],
                "contributing_causes": case["contributing_causes"],
                "confidence_score": case["confidence_score"],
                "findings": [
                    (
                        finding["rule_id"],
                        finding["kind"],
                        finding["severity"],
                        finding["is_material"],
                        finding["observed_a"],
                        finding["observed_b"],
                        tuple(finding["evidence_signals"]),
                    )
                    for finding in sorted(
                        case["findings"],
                        key=lambda item: (item["rule_id"], item["kind"]),
                    )
                ],
            }
            for case in cases
        ],
    }
if __name__ == "__main__":
    raise SystemExit(main())
