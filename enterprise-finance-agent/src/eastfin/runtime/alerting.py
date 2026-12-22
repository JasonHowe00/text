from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Protocol

from eastfin.runtime.risk_router import RouteDecision


@dataclass(frozen=True, slots=True)
class ImMessage:
    channel: str
    title: str
    body: str
    severity: str
    risk_score: float
    routes: tuple[str, ...]
    case_scope: str
    sent_at: str = ""
    payload: dict[str, Any] = None

    def __post_init__(self) -> None:
        if not self.sent_at:
            object.__setattr__(self, "sent_at", datetime.utcnow().isoformat())
        if self.payload is None:
            object.__setattr__(self, "payload", {})

    def to_dict(self) -> dict[str, Any]:
        return {
            "channel": self.channel,
            "title": self.title,
            "body": self.body,
            "severity": self.severity,
            "risk_score": self.risk_score,
            "routes": list(self.routes),
            "case_scope": self.case_scope,
            "sent_at": self.sent_at,
            "payload": dict(self.payload),
        }


class ImChannel(Protocol):
    name: str

    def send(self, message: ImMessage) -> None:
        ...


class FileImChannel:
    def __init__(
        self,
        path_template: str | Path,
        run_id: str = "run",
        metric: str = "revenue",
    ) -> None:
        self.name = "file"
        self.path = Path(
            str(path_template)
            .replace("{run_id}", run_id)
            .replace("{metric}", metric)
        )

    def send(self, message: ImMessage) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(message.to_dict(), ensure_ascii=False, default=str) + "\n")


class WebhookImChannel:
    def __init__(
        self,
        url: str,
        timeout_seconds: int = 30,
    ) -> None:
        self.name = "webhook"
        self.url = url
        self.timeout = timeout_seconds

    def send(self, message: ImMessage) -> None:
        if not self.url:
            raise ValueError("Webhook IM channel has no URL; enable it only with an authorized endpoint.")
        request = urllib.request.Request(
            self.url,
            data=json.dumps(message.to_dict(), ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            response.read()


class AlertDispatcher:
    def __init__(self, channels: Iterable[ImChannel]) -> None:
        self.channels = list(channels)

    def dispatch(self, decisions: Iterable[RouteDecision]) -> list[ImMessage]:
        delivered: list[ImMessage] = []
        for decision in decisions:
            if not decision.im_alert:
                continue
            scope = (
                f"{decision.metric}:{decision.entity}:{decision.period}:{decision.segment}"
            )
            message = ImMessage(
                channel=",".join(channel.name for channel in self.channels),
                title=f"High-risk finding: {decision.primary_route}",
                body=f"Case {decision.case_id} requires review; primary route is {decision.primary_route}.",
                severity=decision.severity,
                risk_score=decision.risk_score,
                routes=decision.routes,
                case_scope=scope,
                payload={
                    "case_id": decision.case_id,
                    "reasons": list(decision.reasons),
                    "material": decision.material,
                    "high_risk": decision.high_risk,
                },
            )
            for channel in self.channels:
                channel.send(message)
            delivered.append(message)
        return delivered
