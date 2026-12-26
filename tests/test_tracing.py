"""Trace serialization, SQLite metadata, replay, and resumption."""

from __future__ import annotations

import json
from pathlib import Path

from recoverbench.agents.runner import AgentRunner
from recoverbench.core.task import ROOT, load_task
from recoverbench.evaluation.metrics import aggregate_metrics
from recoverbench.providers.mock import HeuristicMockProvider
from recoverbench.runner.experiment import ExperimentConfig, ExperimentRunner
from recoverbench.tracing.trace import SQLiteStore, load_trace, replay_trace


def test_trace_serialization_and_replay_hides_internal_faults(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    path = tmp_path / "trace.jsonl"
    AgentRunner(
        task, agent_config="approval_recovery", provider=HeuristicMockProvider(), trace_path=path
    ).run()
    raw = load_trace(path)
    assert len(raw) > 5
    assert any(e["event_type"] == "fault_injected" and not e["visible_to_agent"] for e in raw)
    replayed = replay_trace(path)
    assert not any(e["event_type"] == "fault_injected" and not e["visible_to_agent"] for e in replayed)
    assert all(json.loads(line)["run_id"] == raw[0]["run_id"] for line in path.read_text().splitlines())


def test_sqlite_metadata_and_resume(tmp_results: Path, tmp_path: Path):
    cfg = ExperimentConfig(
        experiment_id="resume_test",
        suite="v1",
        agents=["baseline"],
        model="mock-heuristic",
        repeats=1,
        task_ids=["email_001"],
    )
    first = ExperimentRunner(cfg, results_dir=tmp_results).run()
    assert first["runs"] == 1
    assert (tmp_results / "experiments" / "resume_test" / "report.md").exists()
    store = SQLiteStore(tmp_results / "recoverbench.db")
    assert store.get_aggregates("resume_test")["sample_size"] == 1
    # Resume with a larger task set should skip the completed run
    from dataclasses import replace

    cfg2 = replace(cfg, task_ids=["email_001", "email_010"], resume=True)
    second = ExperimentRunner(cfg2, results_dir=tmp_results).run()
    assert second["runs"] == 2
    rows = store.get_runs("resume_test")
    assert len({r["run_id"] for r in rows}) == 2
    assert aggregate_metrics(rows)["sample_size"] == 2


def test_budget_stops_launches(tmp_results: Path):
    from recoverbench.core.types import ProviderResponse
    from recoverbench.providers.mock import HeuristicMockProvider

    class CostingProvider(HeuristicMockProvider):
        def complete(self, messages, tools, **kwargs) -> ProviderResponse:
            response = super().complete(messages, tools, **kwargs)
            response.cost_usd = 1.0
            return response

    cfg = ExperimentConfig(
        experiment_id="budget_test",
        agents=["baseline"],
        model="mock-heuristic",
        task_ids=["email_001", "email_010", "fs_001"],
        budget_usd=2.0,
    )
    outcome = ExperimentRunner(cfg, results_dir=tmp_results, provider=CostingProvider()).run()
    assert outcome["runs"] == 1
    assert outcome["summary"]["budget_exceeded"] is True
