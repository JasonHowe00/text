from typing import Any
from typing_extensions import TypedDict
from langgraph.graph import END, START, StateGraph
from eastfin.demo import run_demo
class FinanceAgentState(TypedDict, total=False):
    seed: int
    data_dir: str
    keep_data: bool
    reasoning: bool
    case_flow: bool
    case_entity: str
    case_period: str
    case_segment: str
    payload: dict[str, Any]
    run_id: str
def execute(state):
    payload = run_demo(
        seed=state.get("seed", 20261221),
        data_dir=state.get("data_dir") or None,
        keep_data=bool(state.get("keep_data", True)),
        reasoning=bool(state.get("reasoning", True)),
        case_flow=bool(state.get("case_flow", False)),
        case_entity=state.get("case_entity") or None,
        case_period=state.get("case_period") or None,
        case_segment=state.get("case_segment") or None,
    )
    return {"payload": payload, "run_id": payload["run"]["run_id"]}
builder = StateGraph(FinanceAgentState)
builder.add_node("execute", execute)
builder.add_edge(START, "execute")
builder.add_edge("execute", END)
graph = builder.compile()
