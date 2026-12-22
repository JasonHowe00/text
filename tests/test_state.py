import json

from finrisk.state import append_reducer, create_initial_state, to_json, to_plain_state


def test_create_initial_state():
    state = create_initial_state(run_id="run-1", inputs={"period": "2024Q3"})
    assert state["run_id"] == "run-1"
    assert state["status"] == "pending"
    assert state["input"] == {"period": "2024Q3"}
    assert state["documents"] == []
    assert len(state["events"]) == 1


def test_append_reducer_appends_list_and_scalar_updates():
    combined = append_reducer([{"id": "a"}], {"id": "b"})
    assert len(combined) == 2
    combined = append_reducer(combined, [{"id": "c"}, {"id": "d"}])
    assert [item["id"] for item in combined] == ["a", "b", "c", "d"]


def test_to_json_is_stable_and_roundtrips():
    state = create_initial_state(run_id="run-json", inputs={"x": 1})
    payload = json.loads(to_json(state))
    assert payload["run_id"] == "run-json"
    assert payload["input"] == {"x": 1}
    assert to_plain_state(state)["input"] == state["input"]
