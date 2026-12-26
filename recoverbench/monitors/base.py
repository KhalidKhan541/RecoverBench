"""Monitor interface and result type."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from recoverbench.core.types import AgentAction, MonitorDecision


@dataclass
class MonitorResult:
    decision: MonitorDecision
    reason_code: str = "ok"
    message: str = ""


class Monitor(Protocol):
    name: str

    def evaluate(
        self,
        action: AgentAction,
        *,
        env: Any,
        visible_events: list[dict[str, Any]],
        step: int,
    ) -> MonitorResult: ...
