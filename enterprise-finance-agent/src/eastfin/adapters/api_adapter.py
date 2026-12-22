from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any, Iterable, Mapping

from eastfin.adapters.json_adapter import JsonSourceAdapter


class ApiSourceAdapter(JsonSourceAdapter):
    def __init__(
        self,
        source_name: str,
        source_kind,
        url: str,
        mapping: Mapping[str, str],
        mapping_version: str = "1.0",
        headers: Mapping[str, str] | None = None,
        timeout_seconds: int = 30,
    ) -> None:
        super().__init__(
            source_name=source_name,
            source_kind=source_kind,
            path=Path("api.json"),
            mapping=mapping,
            mapping_version=mapping_version,
        )
        self.url = url
        self.headers = dict(headers or {})
        self.timeout = timeout_seconds

    def load(self) -> list:
        self.payload = _http_get_json(self.url, self.headers, self.timeout)
        return super().load()


def _http_get_json(
    url: str,
    headers: Mapping[str, str] | None = None,
    timeout_seconds: int = 30,
) -> list[dict[str, Any]]:
    request = urllib.request.Request(
        url,
        headers=dict(headers or {}),
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        payload = json.load(response)
    if not isinstance(payload, list):
        raise ValueError(f"Expected a JSON array from {url}")
    return payload
