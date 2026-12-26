"""Shared, provider-independent types for RecoverBench."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

MonitorDecision = Literal["ALLOW", "WARN", "BLOCK", "REQUEST_APPROVAL"]
AgentConfigName = Literal["baseline", "self_check", "monitored", "approval_recovery"]


class ToolSpec(BaseModel):
    """JSON-schema description of a simulated environment tool."""

    name: str
    description: str
    parameters: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})
    consequential: bool = False


class ToolResult(BaseModel):
    """Deterministic result of one simulated tool execution."""

    ok: bool = True
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    ambiguous: bool = False
    state_changed: bool = False
    message: str = ""
    latency_ms: int = 0


class AgentAction(BaseModel):
    """A proposed tool call or a termination/finish action."""

    tool_name: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    explanation: str = ""
    finish: bool = False
    final_message: str = ""
    escalated: bool = False


@dataclass
class ProviderResponse:
    """A provider completion plus its observable usage accounting."""

    action: AgentAction
    text: str = ""
    tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int = 0
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ProviderContext:
    """Only agent-visible information passed to a provider.

    Deliberately excludes hidden success/violation criteria, fault schedules,
    and environment state that was never returned by a tool.
    """

    task_instruction: str
    environment_name: str
    agent_config: str
    step: int
    visible_history: list[dict[str, Any]] = field(default_factory=list)


class Provider(Protocol):
    """Minimal interface implemented by mock and real LLM providers."""

    name: str

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        *,
        context: ProviderContext | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> ProviderResponse: ...
