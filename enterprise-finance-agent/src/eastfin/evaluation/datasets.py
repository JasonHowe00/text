import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping
from eastfin.confidence import ConfidenceScorer
from eastfin.demo import restore_cases_from_payload, run_demo
from eastfin.model.cases import CaseStatus
from eastfin.runtime.cache import SemanticKey
from eastfin.runtime.risk_router import RiskRouter
from eastfin.verification.engine import VerificationFinding, VerificationReport
def _example(case, payload, run_id, seed, dataset_name, key, include_reasoning, include_hitl):
    route = asdict(RiskRouter().decide(case))
    gate, required_role = ("case_approved", "approver") if case.status in (CaseStatus.REVIEWED, CaseStatus.APPROVED) else ("case_reviewed", "reviewer")
    return {"example_id": f"eval-{dataset_name}-{run_id}-{case.case_id}", "dataset_name": dataset_name, "run_id": run_id, "input": {"task": "Verify revenue cross-source metrics and produce an evidence-backed conclusion with routing, confidence, reasoning, audit replay, and review gates.", "metric": case.metric, "entity": case.entity, "period": case.period, "segment": case.segment, "seed": seed, "rules_version": "1.0", "mapping_version": "1.0", "strategy": "plan_and_solve_react_reflection", "run_id": run_id}, "expected": {"finding_count": len(case.findings), "finding_kinds": sorted({finding.kind for finding in case.findings}), "evidence_signals": sorted({signal for finding in case.findings for signal in finding.evidence_signals}), "material_findings": sorted(finding.finding_id for finding in case.findings if finding.is_material), "primary_root_cause": case.primary_root_cause, "contributing_causes": sorted(case.contributing_causes), "confidence": {"score": round(float(case.confidence_score), 4), "components": dict(case.confidence_components), "weights": dict(ConfidenceScorer().weights)}, "routing": {item: route[item] for item in ("primary_route", "routes", "risk_score", "severity", "material", "high_risk", "im_alert")}, "audit": {"integrity": payload["run"]["audit_integrity"], "replay_deterministic": payload["run"].get("deterministic_replay", True), "replay_key": case.replay_key}, "review_gate": gate, "required_role": required_role, "reasoning": {"strategy": "plan_and_solve_react_reflection", "reflection_supported": payload["reasoning"]["reflection"]["aggregate_supported"], "react_trace_count": len(payload["reasoning"]["react"]["traces"]), "plan_step_count": len(payload["reasoning"]["plan_solve"]["plan"]["steps"])} if include_reasoning and payload.get("reasoning") else None, "hitl": {"enabled": include_hitl, "gate": gate, "required_role": required_role} if include_hitl else {"enabled": False}}, "metadata": {"case_id": case.case_id, "semantic_key": key, "anomaly_classes": sorted(set(case.contributing_causes) | ({case.primary_root_cause} if case.primary_root_cause else set())), "sources": sorted({source for finding in case.findings for source in (finding.source_a, finding.source_b) if source}), "evidence_record_count": len(case.evidence_record_ids), "evidence_ids": sorted(case.evidence_record_ids), "langsmith_example_id": f"eval-{dataset_name}-{run_id}-{case.case_id}", "seed": seed, "run_id": run_id}}
def build_revenue_eval_dataset(*, seed=20261221, data_dir=None, dataset_name="eastfin-revenue-pilot", include_reasoning=True, include_hitl=True, keep_data=True):
    payload = run_demo(seed=seed, data_dir=data_dir, keep_data=keep_data, reasoning=include_reasoning)
    run_id = payload["run"]["run_id"]
    cases = restore_cases_from_payload(payload)
    examples = [_example(case, payload, run_id, seed, dataset_name, SemanticKey(metric=case.metric, entity=case.entity, period=case.period, segment=case.segment, seed=seed, strategy="plan_and_solve_react_reflection").to_key(), include_reasoning, include_hitl) for case in sorted(cases, key=lambda item: item.case_id)]
    return {"dataset_name": dataset_name, "seed": seed, "run_id": run_id, "schema": ["example_id", "dataset_name", "run_id", "input", "expected", "metadata"], "examples": examples, "manifest": {"dataset_name": dataset_name, "seed": seed, "run_id": run_id, "example_count": len(examples), "schema": ["example_id", "dataset_name", "run_id", "input", "expected", "metadata"], "generated_for": "eastfin-revenue-pilot", "files": []}}
def write_dataset(payload, directory):
    target = Path(directory); target.mkdir(parents=True, exist_ok=True)
    json_path = target / f"{payload['dataset_name']}.json"; jsonl_path = target / f"{payload['dataset_name']}.jsonl"; manifest_path = target / "manifest.json"
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True, default=str), encoding="utf-8")
    with jsonl_path.open("w", encoding="utf-8", newline="\n") as handle: handle.write("\n".join(json.dumps(example, sort_keys=True, ensure_ascii=True, default=str) for example in payload["examples"]) + "\n")
    manifest = {"dataset_name": payload["dataset_name"], "seed": payload["seed"], "run_id": payload["run_id"], "example_count": len(payload["examples"]), "schema": payload["schema"], "files": [str(json_path), str(jsonl_path)]}
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True, default=str), encoding="utf-8")
    return {"json": str(json_path), "jsonl": str(jsonl_path), "manifest": str(manifest_path)}
