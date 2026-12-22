"""Small, dependency-free execution helpers used across the platform."""

from __future__ import annotations

import copy
import hashlib
import json
import random
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Mapping


def new_id(prefix: str = "id") -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def stable_json_dumps(value: Any, **kwargs: Any) -> str:
    """Deterministic JSON for hashing and content addressing."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, **kwargs)


def content_hash(value: Any) -> str:
    return hashlib.sha256(stable_json_dumps(value).encode("utf-8")).hexdigest()


def deep_merge(base: Mapping[str, Any], overlay: Mapping[str, Any]) -> dict[str, Any]:
    """Recursively merge overlay into a copy of base."""
    result = copy.deepcopy(dict(base))
    for key, value in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


def call_with_retry(
    fn: Callable[[], Any],
    *,
    attempts: int = 3,
    base_delay: float = 0.05,
    max_delay: float = 1.0,
    backoff: float = 2.0,
    jitter: bool = True,
    exceptions: tuple[type[BaseException], ...] = (Exception,),
    on_retry: Callable[[int, BaseException, float], None] | None = None,
) -> Any:
    """Call fn with exponential backoff; re-raise after the last attempt."""
    if attempts < 1:
        raise ValueError("attempts must be >= 1")
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except exceptions as exc:
            if attempt == attempts:
                raise
            delay = min(max_delay, base_delay * (backoff ** (attempt - 1)))
            if jitter:
                delay *= random.uniform(0.5, 1.5)
            if on_retry is not None:
                on_retry(attempt, exc, delay)
            time.sleep(delay)
    raise AssertionError("unreachable")


def call_with_timeout(fn: Callable[[], Any], *, timeout_seconds: float) -> Any:
    """Call fn in a worker thread and fail if it exceeds the timeout."""
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(fn)
    try:
        return future.result(timeout=timeout_seconds)
    except TimeoutError:
        pool.shutdown(wait=False, cancel_futures=True)
        raise TimeoutError(f"call exceeded {timeout_seconds}s") from None


@dataclass(frozen=True)
class CallResult:
    ok: bool
    value: Any = None
    error: BaseException | None = None


def safe_call(
    fn: Callable[[], Any],
    *,
    attempts: int = 1,
    timeout_seconds: float | None = None,
) -> CallResult:
    """Run fn and capture the result or exception instead of raising."""
    try:
        if timeout_seconds is not None:
            value = call_with_timeout(fn, timeout_seconds=timeout_seconds)
        elif attempts > 1:
            value = call_with_retry(fn, attempts=attempts)
        else:
            value = fn()
        return CallResult(ok=True, value=value)
    except BaseException as exc:
        return CallResult(ok=False, error=exc)
