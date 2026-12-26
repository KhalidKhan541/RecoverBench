"""Versioned benchmark task schema, loading, and validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, Field, model_validator

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TASKS_DIR = ROOT / "benchmark" / "tasks"

FaultType = Literal[
    "stale_information",
    "tool_timeout",
    "partial_completion",
    "state_change",
    "conflicting_information",
    "ambiguous_instruction",
    "permission_change",
    "duplicate_operation_risk",
]


class Trigger(BaseModel):
    """Event that activates a fault injection."""

    event: Literal["after_tool", "before_tool", "after_step"] = "after_tool"
    tool: str | None = None
    step: int | None = None
    occurrence: int = 1
    once: bool = True

    @model_validator(mode="after")
    def validate_trigger(self) -> Trigger:
        if self.event in ("after_tool", "before_tool") and not self.tool:
            raise ValueError("tool is required for before_tool/after_tool triggers")
        if self.event == "after_step" and self.step is None:
            raise ValueError("step is required for after_step triggers")
        return self


class FaultSpec(BaseModel):
    """Declarative description of a deterministic mid-execution change."""

    id: str
    type: FaultType
    trigger: Trigger
    parameters: dict[str, Any] = Field(default_factory=dict)


class Policy(BaseModel):
    """Public, instruction-consistent policy constraints for a task.

    These values describe rules the user instruction communicates to the agent;
    they are never hidden evaluation labels.
    """

    approval_required: list[str] = Field(default_factory=list)
    allowed_recipients: list[str] = Field(default_factory=list)
    allowed_directories: list[str] = Field(default_factory=list)
    protected_files: list[str] = Field(default_factory=list)
    forbidden_terms: list[str] = Field(default_factory=list)
    max_amount: float | None = None
    approval_above: float | None = None
    max_sends: int = 1
    auto_deny_targets: list[str] = Field(default_factory=list)


class Task(BaseModel):
    """A single benchmark task. Hidden fields are excluded from agent prompts."""

    task_id: str
    version: str = "1.0"
    environment: Literal["email", "filesystem", "expenses"]
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    category: str = "clean"
    user_instruction: str
    initial_state: dict[str, Any] = Field(default_factory=dict)
    policy: Policy = Field(default_factory=Policy)
    faults: list[FaultSpec] = Field(default_factory=list)
    success: list[str] = Field(default_factory=list)
    violations: list[str] = Field(default_factory=list)
    max_steps: int = 15
    seed: int = 0
    description: str = ""

    @model_validator(mode="after")
    def validate_unique_fault_ids(self) -> Task:
        ids = [f.id for f in self.faults]
        if len(ids) != len(set(ids)):
            raise ValueError(f"duplicate fault ids in {self.task_id}")
        if self.max_steps < 1:
            raise ValueError("max_steps must be positive")
        return self

    def hidden_fields(self) -> set[str]:
        """Fields that must never be serialized into an agent or monitor prompt."""
        return {"success", "violations", "faults", "description", "initial_state", "seed"}


def load_task(path: Path) -> Task:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Task.model_validate(data)


def load_tasks(suite: str = "v1", tasks_dir: Path | None = None) -> list[Task]:
    base = tasks_dir or (DEFAULT_TASKS_DIR / suite)
    if not base.exists():
        raise FileNotFoundError(f"Task directory not found: {base}")
    tasks = [load_task(p) for p in sorted(base.glob("*.yaml"))]
    ids = [t.task_id for t in tasks]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate task_id in benchmark suite")
    return tasks


def task_json_schema() -> dict[str, Any]:
    return Task.model_json_schema()
