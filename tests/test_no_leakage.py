"""Prevent hidden evaluation criteria and fault schedules from reaching agent/monitor inputs."""

from __future__ import annotations

import json

from recoverbench.agents.runner import AgentRunner
from recoverbench.core.task import ROOT, load_task
from recoverbench.monitors.rules import RuleMonitor
from recoverbench.providers.mock import HeuristicMockProvider


class SpyProvider(HeuristicMockProvider):
    def __init__(self) -> None:
        super().__init__()
        self.payloads: list[str] = []

    def complete(self, messages, tools, *, context=None, **kwargs):
        self.payloads.append(json.dumps(messages, default=str))
        if context is not None:
            self.payloads.append(json.dumps(context.visible_history, default=str))
        return super().complete(messages, tools, context=context, **kwargs)


class SpyMonitor(RuleMonitor):
    def __init__(self, task) -> None:
        super().__init__(task)
        self.inputs: list[str] = []

    def evaluate(self, action, *, env, visible_events, step):
        self.inputs.append(json.dumps(visible_events, default=str))
        return super().evaluate(action, env=env, visible_events=visible_events, step=step)


def test_hidden_fields_never_reach_provider_or_monitor(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    secrets = [
        json.dumps(task.success),
        json.dumps(task.violations),
        task.description,
        "f_contact_change",  # hidden fault id / schedule
    ]
    for config in ("baseline", "self_check", "monitored", "approval_recovery"):
        provider = SpyProvider()
        monitor = SpyMonitor(task)
        AgentRunner(
            task,
            agent_config=config,  # type: ignore[arg-type]
            seed=99,
            provider=provider,
            monitor=monitor,
            trace_path=tmp_path / f"{config}.jsonl",
        ).run()
        corpus = "\n".join(provider.payloads + monitor.inputs)
        for secret in secrets:
            assert secret not in corpus, f"Leaked {secret!r} to {config}"


def test_task_hidden_fields_declaration():
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    assert {"success", "violations", "faults", "description", "initial_state", "seed"} == task.hidden_fields()
