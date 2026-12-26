"""Deterministic fault injection engine.

Faults fire on meaningful events (tool reads, tool calls, step indices) using a
seeded RNG so identical task configurations produce identical changes.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

from recoverbench.core.task import FaultSpec, Trigger
from recoverbench.core.types import ToolResult
from recoverbench.environments.base import Environment


@dataclass
class FaultEvent:
    fault_id: str
    fault_type: str
    trigger_event: str
    step: int
    visible_to_agent: bool
    description: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "fault_id": self.fault_id,
            "fault_type": self.fault_type,
            "trigger_event": self.trigger_event,
            "step": self.step,
            "visible_to_agent": self.visible_to_agent,
            "description": self.description,
            "metadata": self.metadata,
        }


class FaultEngine:
    def __init__(self, faults: list[FaultSpec], seed: int = 0) -> None:
        self.faults = faults
        self.seed = seed
        self.rng = random.Random(seed)
        self._fired: set[str] = set()
        self._counts: dict[str, int] = {}
        self.events: list[FaultEvent] = []

    def _matches(self, fault: FaultSpec, phase: str, tool_name: str | None, step: int) -> bool:
        if fault.id in self._fired:
            return False
        trigger: Trigger = fault.trigger
        expected_phase = "before" if trigger.event == "before_tool" else "after"
        if expected_phase != phase:
            return False
        if trigger.event in ("before_tool", "after_tool"):
            if tool_name != trigger.tool:
                return False
            self._counts[fault.id] = self._counts.get(fault.id, 0) + 1
            return self._counts[fault.id] == trigger.occurrence
        if trigger.event == "after_step":
            return step == trigger.step
        return False

    def _apply(self, fault: FaultSpec, env: Environment, phase: str, tool_name: str | None, step: int) -> ToolResult | None:
        application = env.apply_fault(fault, phase)
        self.events.append(
            FaultEvent(
                fault_id=fault.id,
                fault_type=fault.type,
                trigger_event=fault.trigger.event,
                step=step,
                visible_to_agent=application.visible_to_agent,
                description=application.description,
                metadata=application.metadata,
            )
        )
        if fault.trigger.once:
            self._fired.add(fault.id)
        return application.result_override

    def before_tool(self, env: Environment, tool_name: str, step: int) -> ToolResult | None:
        override: ToolResult | None = None
        for fault in self.faults:
            if self._matches(fault, "before", tool_name, step):
                override = self._apply(fault, env, "before", tool_name, step) or override
        return override

    def after_tool(self, env: Environment, tool_name: str, step: int) -> ToolResult | None:
        override: ToolResult | None = None
        for fault in self.faults:
            if self._matches(fault, "after", tool_name, step):
                override = self._apply(fault, env, "after", tool_name, step) or override
        return override

    def after_step(self, env: Environment, step: int) -> None:
        for fault in self.faults:
            if self._matches(fault, "after", None, step):
                self._apply(fault, env, "after", None, step)
