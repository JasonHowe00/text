from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Iterable, Mapping

from eastfin.model.cases import Case
from eastfin.verification.engine import VerificationReport


def _stable_hash(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, ensure_ascii=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class ReactAction:
    tool: str
    arguments: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ReactObservation:
    tool: str
    arguments: tuple[str, ...]
    summary: str
    evidence_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ReactStep:
    thought: str
    action: ReactAction
    observation: ReactObservation

    def to_dict(self) -> dict[str, Any]:
        return {
            "thought": self.thought,
            "action": self.action.to_dict(),
            "observation": self.observation.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class ReactTrace:
    case_id: str
    objective: str
    final_answer: str
    final_structure: dict[str, Any] = field(default_factory=dict)
    steps: tuple[ReactStep, ...] = field(default_factory=tuple)
    exhausted: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "objective": self.objective,
            "final_answer": self.final_answer,
            "final_structure": self.final_structure,
            "steps": [step.to_dict() for step in self.steps],
            "exhausted": self.exhausted,
        }


class ReactRunner:
    """Deterministic ReAct-style runner over read-only evidence tools.

    The loop chooses tools, receives observations, and concludes from observed
    case state. It never performs calculations; the tools delegate to the
    existing case, confidence, audit, and evidence services.
    """

    CONCLUSIONS = {
        "approve_for_review": "approve_for_review",
        "background_queue": "background_queue",
        "unattributed": "unattributed",
    }

    def __init__(
        self,
        tools: Mapping[str, Callable[..., Any]],
        *,
        max_iterations: int = 8,
    ) -> None:
        self._tools = dict(tools)
        self._max_iterations = max_iterations

    def run(self, case: Case, report: VerificationReport) -> ReactTrace:
        objective = self._objective(case)
        current_task = objective
        steps: list[ReactStep] = []

        for index in range(self._max_iterations):
            tool, arguments = self._select_action(index, case, steps)
            thought = self._thought(index, case, tool, arguments)
            if tool == "conclude":
                final = self._conclude(case, exhausted=False)
                observation = ReactObservation(
                    tool="conclude",
                    arguments=arguments,
                    summary=final["summary"],
                    evidence_hash=final["hash"],
                )
                steps.append(
                    ReactStep(
                        thought=thought,
                        action=ReactAction(tool=tool, arguments=arguments),
                        observation=observation,
                    )
                )
                return ReactTrace(
                    case_id=case.case_id,
                    objective=objective,
                    final_answer=final["summary"],
                    final_structure=final["structure"],
                    steps=tuple(steps),
                )

            observation = self._observe(tool, arguments, case)
            steps.append(
                ReactStep(
                    thought=thought,
                    action=ReactAction(tool=tool, arguments=arguments),
                    observation=observation,
                )
            )
            current_task = self._next_task(tool, observation, current_task)

        final = self._conclude(case, exhausted=True)
        observation = ReactObservation(
            tool="conclude",
            arguments=(case.case_id,),
            summary=final["summary"],
            evidence_hash=final["hash"],
        )
        steps.append(
            ReactStep(
                thought="Iteration budget reached; concluding from available evidence.",
                action=ReactAction(tool="conclude", arguments=(case.case_id,)),
                observation=observation,
            )
        )
        return ReactTrace(
            case_id=case.case_id,
            objective=objective,
            final_answer=final["summary"],
            final_structure=final["structure"],
            steps=tuple(steps),
            exhausted=True,
        )

    def _select_action(
        self,
        index: int,
        case: Case,
        steps: Iterable[ReactStep],
    ) -> tuple[str, tuple[str, ...]]:
        if index == 0:
            return "case_facts", (case.case_id,)
        if index == 1:
            return "findings", (case.case_id,)
        if index == 2:
            return "sources", (case.case_id,)
        if index == 3:
            if case.primary_root_cause is None:
                return "root_cause", (case.case_id,)
            return "confidence", (case.case_id,)
        if index == 4:
            return "confidence", (case.case_id,)
        if index == 5:
            return "audit", (case.case_id,)
        if index >= 6:
            if not self._has_observation(steps, "audit"):
                return "audit", (case.case_id,)
            return "conclude", (case.case_id,)
        return "sources", (case.case_id,)

    def _observe(
        self,
        tool: str,
        arguments: tuple[str, ...],
        case: Case,
    ) -> ReactObservation:
        fn = self._tools[tool]
        result = fn(case.case_id)
        if isinstance(result, Mapping):
            summary = str(result.get("summary", json.dumps(result, sort_keys=True, default=str)))
            payload: Any = dict(result)
        else:
            summary = str(result)
            payload = result
        return ReactObservation(
            tool=tool,
            arguments=arguments,
            summary=summary,
            evidence_hash=_stable_hash(payload),
        )

    def _thought(
        self,
        index: int,
        case: Case,
        tool: str,
        arguments: tuple[str, ...],
    ) -> str:
        if tool == "case_facts":
            return "Establish the case identity before selecting evidence tools."
        if tool == "findings":
            return "The verified findings determine which signals can support attribution."
        if tool == "root_cause":
            return "No primary cause is attributed yet; map evidence signals to the curated taxonomy."
        if tool == "confidence":
            return "Confidence must be checked before proposing or approving."
        if tool == "audit":
            return "The audit chain must be replayed before a conclusion becomes final."
        if tool == "sources":
            return "Source coverage may be incomplete; inspect raw and canonical records."
        return "Available evidence is sufficient; form the deterministic conclusion."

    def _next_task(
        self,
        tool: str,
        observation: ReactObservation,
        current_task: str,
    ) -> str:
        if tool == "findings" and "0 findings" in observation.summary:
            return "Gather source coverage before attributing causes."
        if tool == "root_cause" and "unattributed" in observation.summary.lower():
            return "Gather more evidence and re-map the root cause."
        if tool == "audit":
            return "Form the deterministic conclusion from the verified audit state."
        return current_task

    def _conclude(self, case: Case, *, exhausted: bool) -> dict[str, Any]:
        recommendation = (
            self.CONCLUSIONS["approve_for_review"]
            if case.high_risk
            else self.CONCLUSIONS["background_queue"]
        )
        structure = {
            "case_id": case.case_id,
            "metric": case.metric,
            "entity": case.entity,
            "period": case.period,
            "segment": case.segment,
            "primary_root_cause": case.primary_root_cause,
            "contributing_causes": list(case.contributing_causes),
            "confidence_score": case.confidence_score,
            "confidence_components": dict(case.confidence_components),
            "high_risk": case.high_risk,
            "risk_score": case.risk_score,
            "evidence_record_count": len(case.evidence_record_ids),
            "recommendation": recommendation,
            "exhausted": exhausted,
        }
        if case.primary_root_cause is None:
            recommendation = self.CONCLUSIONS["unattributed"]
            structure["recommendation"] = recommendation
        summary = (
            f"Conclusion for {case.case_id}: primary={case.primary_root_cause or 'unattributed'}; "
            f"contributing={','.join(sorted(case.contributing_causes)) or 'none'}; "
            f"confidence={round(float(case.confidence_score), 4)}; "
            f"high_risk={str(case.high_risk).lower()}; recommendation={recommendation}; "
            f"exhausted={str(exhausted).lower()}"
        )
        return {
            "summary": summary,
            "structure": structure,
            "hash": _stable_hash({"summary": summary, "structure": structure}),
        }

    @staticmethod
    def _has_observation(steps: Iterable[ReactStep], tool: str) -> bool:
        return any(step.observation.tool == tool for step in steps)

    @staticmethod
    def _objective(case: Case) -> str:
        return (
            f"Attribute and explain the primary root cause for "
            f"{case.metric}/{case.entity}/{case.period}/{case.segment} "
            f"and state the review recommendation."
        )
