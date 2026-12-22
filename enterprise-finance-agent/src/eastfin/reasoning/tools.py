from __future__ import annotations

from typing import Any, Callable, Iterable

from eastfin.audit.audit_trail import AuditTrail
from eastfin.model.cases import Case


def make_case_facts_tool(
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    by_id = {case.case_id: case for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        case = by_id[case_id]
        facts = {
            "case_id": case.case_id,
            "metric": case.metric,
            "entity": case.entity,
            "period": case.period,
            "segment": case.segment,
            "status": case.status.value,
            "high_risk": case.high_risk,
        }
        return {
            "summary": (
                f"Case {case_id} is {case.metric}/{case.entity}/"
                f"{case.period}/{case.segment} with high_risk="
                f"{str(case.high_risk).lower()}."
            ),
            "facts": facts,
        }

    return tool


def make_findings_tool(
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    by_id = {case.case_id: case for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        case = by_id[case_id]
        finding_ids = [finding.finding_id for finding in case.findings]
        return {
            "summary": (
                f"Case {case_id} has {len(finding_ids)} findings "
                "attached from the verification report."
            ),
            "finding_ids": finding_ids,
        }

    return tool


def make_sources_tool(
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    by_id = {case.case_id: case for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        case = by_id[case_id]
        source_names = sorted(
            {
                source
                for finding in case.findings
                for source in (finding.source_a, finding.source_b)
                if source
            }
        )
        return {
            "summary": (
                f"Case {case_id} has evidence from "
                f"{len(source_names)} sources: {', '.join(source_names)}."
            ),
            "source_names": source_names,
        }

    return tool


def make_audit_tool(
    audit: AuditTrail,
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    case_ids = {case.case_id for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        entries = [
            entry
            for entry in audit.entries
            if entry.scope_key == case_id and case_id in case_ids
        ]
        integrity = audit.verify_integrity()
        return {
            "summary": (
                f"Audit chain integrity is {str(integrity).lower()} "
                f"with {len(entries)} entries for case {case_id}."
            ),
            "entry_count": len(entries),
            "integrity": integrity,
        }

    return tool


def make_root_cause_tool(
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    by_id = {case.case_id: case for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        case = by_id[case_id]
        return {
            "summary": (
                f"Primary root cause for {case_id} is "
                f"{case.primary_root_cause or 'not yet attributed'}."
            ),
            "primary": case.primary_root_cause,
            "contributing": list(case.contributing_causes),
        }

    return tool


def make_confidence_tool(
    cases: Iterable[Case],
) -> Callable[[str], dict[str, Any]]:
    by_id = {case.case_id: case for case in cases}

    def tool(case_id: str) -> dict[str, Any]:
        case = by_id[case_id]
        return {
            "summary": (
                f"Composite confidence for {case_id} is "
                f"{case.confidence_score} with five components."
            ),
            "confidence_score": case.confidence_score,
            "components": dict(case.confidence_components),
        }

    return tool
