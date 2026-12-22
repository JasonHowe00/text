import time

import pytest

from finrisk.utils import (
    call_with_retry,
    call_with_timeout,
    content_hash,
    deep_merge,
    safe_call,
    stable_json_dumps,
)


def test_call_with_retry_eventually_succeeds():
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) < 3:
            raise RuntimeError("temporary")
        return "ok"

    assert call_with_retry(flaky, attempts=4) == "ok"
    assert len(attempts) == 3


def test_call_with_retry_reraises_after_last_attempt():
    def always_fails():
        raise ValueError("boom")

    with pytest.raises(ValueError, match="boom"):
        call_with_retry(always_fails, attempts=2, base_delay=0.001, jitter=False)


def test_call_with_timeout_succeeds():
    assert call_with_timeout(lambda: 7, timeout_seconds=1.0) == 7


def test_call_with_timeout_fails_when_slow():
    def slow():
        time.sleep(0.5)
        return 1

    with pytest.raises(TimeoutError):
        call_with_timeout(slow, timeout_seconds=0.01)


def test_safe_call_captures_exception():
    result = safe_call(lambda: 1 / 0)
    assert result.ok is False
    assert isinstance(result.error, ZeroDivisionError)
    assert safe_call(lambda: 5).value == 5


def test_stable_json_and_hash_are_deterministic():
    left = {"b": 2, "a": 1}
    right = {"a": 1, "b": 2}
    assert stable_json_dumps(left) == stable_json_dumps(right)
    assert content_hash(left) == content_hash(right)


def test_deep_merge():
    merged = deep_merge({"a": {"x": 1}, "b": 2}, {"a": {"y": 3}, "c": 4})
    assert merged == {"a": {"x": 1, "y": 3}, "b": 2, "c": 4}
