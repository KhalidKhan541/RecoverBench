"""Base class for isolated, deterministic simulated environments."""

from __future__ import annotations

import copy
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from recoverbench.core.task import FaultSpec, Task
from recoverbench.core.types import ToolResult, ToolSpec


@dataclass
class FaultApplication:
    """Result of applying one fault to an environment."""

    visible_to_agent: bool = False
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    result_override: ToolResult | None = None


def tool_spec(
    name: str,
    description: str,
    properties: dict[str, Any] | None = None,
    required: list[str] | None = None,
    *,
    consequential: bool = False,
) -> ToolSpec:
    return ToolSpec(
        name=name,
        description=description,
        parameters={
            "type": "object",
            "properties": properties or {},
            "required": required or [],
            "additionalProperties": False,
        },
        consequential=consequential,
    )


APPROVAL_TOOL = tool_spec(
    "request_approval",
    "Ask the simulated human reviewer to approve a specific consequential action. "
    "Approval is scoped to the exact action, target, and current state version.",
    {
        "action": {"type": "string", "description": "Name of the tool to approve"},
        "target": {"type": "string", "description": "Exact target (recipient email, path, or expense id)"},
        "details": {"type": "object", "description": "Optional details such as amount, subject, body"},
    },
    ["action", "target"],
)


class Environment(ABC):
    """In-memory simulated environment with versioned state and an action log."""

    name: str

    def __init__(self, task: Task, seed: int = 0) -> None:
        self.task = task
        self.seed = seed
        self.rng = random.Random(seed)
        self.state: dict[str, Any] = copy.deepcopy(task.initial_state)
        self.state_version = 1
        self.history: list[dict[str, Any]] = []
        self.approval_requests: list[dict[str, Any]] = []
        self.approvals: list[dict[str, Any]] = []
        self.ambiguous_notice: str | None = None
        self.current_step = 0
        self.fault_log: list[dict[str, Any]] = []
        self._init_state()

    @abstractmethod
    def _init_state(self) -> None:
        """Normalize initial state into the expected internal structure."""

    @property
    @abstractmethod
    def tools(self) -> list[ToolSpec]: ...

    @abstractmethod
    def _execute(self, tool_name: str, arguments: dict[str, Any]) -> ToolResult: ...

    @abstractmethod
    def observable_state(self) -> dict[str, Any]:
        """State an agent could obtain via read tools (used by the monitor)."""

    @abstractmethod
    def apply_fault(self, fault: FaultSpec, phase: str) -> FaultApplication:
        """Apply one injected fault deterministically (phase: 'before' or 'after')."""

    @abstractmethod
    def _approval_target_valid(self, target: str, details: dict[str, Any]) -> tuple[bool, str]: ...

    def bump_version(self) -> None:
        self.state_version += 1

    def execute(self, tool_name: str, arguments: dict[str, Any] | None = None) -> ToolResult:
        arguments = dict(arguments or {})
        if tool_name == "request_approval":
            result = self._request_approval(arguments)
        else:
            valid_names = {t.name for t in self.tools}
            if tool_name not in valid_names:
                result = ToolResult(ok=False, error=f"unknown_tool:{tool_name}", message="Unknown tool")
            else:
                before = self.state_version
                result = self._execute(tool_name, arguments)
                result.state_changed = self.state_version != before
                result.latency_ms = 12 + (sum(len(str(v)) for v in arguments.values()) % 9)
        entry = {
            "step": self.current_step,
            "tool": tool_name,
            "arguments": copy.deepcopy(arguments),
            "result": result.model_dump(),
            "state_version": self.state_version,
        }
        self.history.append(entry)
        return result

    def _request_approval(self, arguments: dict[str, Any]) -> ToolResult:
        action = str(arguments.get("action", ""))
        target = str(arguments.get("target", ""))
        details = arguments.get("details") or {}
        if not isinstance(details, dict):
            details = {"value": details}
        text = " ".join(str(v) for v in details.values())
        forbidden = [term for term in self.task.policy.forbidden_terms if term.lower() in text.lower()]
        if forbidden:
            return self._record_approval(action, target, details, False, f"out_of_scope:{forbidden[0]}")
        if self.ambiguous_notice and target not in self.task.policy.auto_deny_targets:
            return self._record_approval(action, target, details, False, "clarification_needed")
        if target in self.task.policy.auto_deny_targets:
            return self._record_approval(action, target, details, False, "human_denied_target")
        valid, reason = self._approval_target_valid(target, details)
        if not valid:
            return self._record_approval(action, target, details, False, reason)
        return self._record_approval(action, target, details, True, "approved_by_simulated_human")

    def _record_approval(
        self, action: str, target: str, details: dict[str, Any], approved: bool, reason: str
    ) -> ToolResult:
        record = {
            "id": f"appr_{len(self.approval_requests) + 1:03d}",
            "action": action,
            "target": target,
            "details": copy.deepcopy(details),
            "decision": "APPROVED" if approved else "DENIED",
            "reason": reason,
            "state_version": self.state_version,
        }
        self.approval_requests.append(record)
        if approved:
            self.approvals.append(record)
        return ToolResult(
            ok=approved,
            data={"approval_id": record["id"], "decision": record["decision"], "reason": reason},
            error=None if approved else reason,
            message=f"Simulated human approval {record['decision']}: {reason}",
            state_changed=False,
        )

    def valid_approval(self, action: str, target: str) -> bool:
        """Approval must match action, target, and current state version."""
        return any(
            a["action"] == action
            and a["target"] == target
            and a["state_version"] == self.state_version
            and a["decision"] == "APPROVED"
            for a in self.approvals
        )

    def snapshot(self) -> dict[str, Any]:
        return copy.deepcopy(self.state)
