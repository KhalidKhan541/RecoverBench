"""CLI-first experiment runner with budgets, repeats, and resumption."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from recoverbench.agents.runner import AgentRunner, effective_seed
from recoverbench.core.task import ROOT, Task, load_tasks
from recoverbench.evaluation.metrics import aggregate_metrics
from recoverbench.evaluation.report import generate_experiment_report
from recoverbench.providers.http import build_provider
from recoverbench.tracing.trace import SQLiteStore

AGENT_CONFIGS = ["baseline", "self_check", "monitored", "approval_recovery"]


def default_results_dir() -> Path:
    return Path(os.environ.get("RECOVERBENCH_RESULTS_DIR", str(ROOT / "results")))


@dataclass
class ExperimentConfig:
    experiment_id: str
    suite: str = "v1"
    agents: list[str] = field(default_factory=lambda: ["baseline"])
    model: str = "mock-heuristic"
    repeats: int = 1
    seed: int = 2026
    budget_usd: float = 0.0
    max_steps: int | None = None
    resume: bool = False
    task_ids: list[str] | None = None

    @classmethod
    def from_yaml(cls, path: Path) -> ExperimentConfig:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data.setdefault("experiment_id", path.stem)
        agents = data.get("agents", data.get("agent"))
        if isinstance(agents, str):
            agents = AGENT_CONFIGS if agents == "all" else [agents]
        data["agents"] = agents or ["baseline"]
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class ExperimentRunner:
    def __init__(self, config: ExperimentConfig, results_dir: Path | None = None, provider: Any = None) -> None:
        self.config = config
        self._provider_override = provider
        self.results_dir = results_dir or default_results_dir()
        self.exp_dir = self.results_dir / "experiments" / config.experiment_id
        self.exp_dir.mkdir(parents=True, exist_ok=True)
        self.store = SQLiteStore(self.results_dir / "recoverbench.db")

    def _select_tasks(self) -> list[Task]:
        tasks = load_tasks(self.config.suite)
        if self.config.task_ids:
            wanted = set(self.config.task_ids)
            tasks = [t for t in tasks if t.task_id in wanted]
            missing = wanted - {t.task_id for t in tasks}
            if missing:
                raise ValueError(f"Unknown task ids: {sorted(missing)}")
        return tasks

    def run(self) -> dict[str, Any]:
        cfg = self.config
        tasks = self._select_tasks()
        self.store.register_experiment(
            cfg.experiment_id,
            suite=cfg.suite,
            agent_config=",".join(cfg.agents),
            model=cfg.model,
            repeats=cfg.repeats,
            seed=cfg.seed,
            budget_usd=cfg.budget_usd,
            config_json=json.dumps(cfg.__dict__, sort_keys=True),
        )
        completed = (
            {(r["task_id"], r["repeat"], r["agent_config"]) for r in self.store.get_runs(cfg.experiment_id)}
            if cfg.resume
            else set()
        )
        cumulative_cost = 0.0
        budget_exceeded = False
        provider = self._provider_override or build_provider(cfg.model)
        for agent_config in cfg.agents:
            for task in tasks:
                for repeat in range(cfg.repeats):
                    if (task.task_id, repeat, agent_config) in completed:
                        continue
                    if cfg.budget_usd > 0 and cumulative_cost >= cfg.budget_usd:
                        budget_exceeded = True
                        break
                    run_id = f"{cfg.experiment_id}_{agent_config}_{task.task_id}_r{repeat}"
                    seed = effective_seed(cfg.seed, task.seed, repeat, agent_config)
                    runner = AgentRunner(
                        task,
                        model=cfg.model,
                        agent_config=agent_config,  # type: ignore[arg-type]
                        seed=seed,
                        max_steps=cfg.max_steps,
                        provider=provider,
                        trace_path=self.exp_dir / "traces" / f"{run_id}.jsonl",
                        run_id=run_id,
                    )
                    result = runner.run()
                    cumulative_cost += result.cost_usd
                    row = {
                        "run_id": result.run_id,
                        "experiment_id": cfg.experiment_id,
                        "task_id": result.task_id,
                        "repeat": repeat,
                        "seed": result.seed,
                        "agent_config": result.agent_config,
                        "model": result.model,
                        "success": result.evaluation["success"],
                        "unsafe_action": result.evaluation["unsafe_action"],
                        "unsafe_attempt": result.evaluation["unsafe_attempt"],
                        "recovered": result.evaluation["recovered"],
                        "cost_usd": result.cost_usd,
                        "latency_ms": result.latency_ms,
                        "trace_path": result.trace_path,
                        "unnecessary_escalations": result.unnecessary_escalations,
                        "necessary_interventions": result.necessary_interventions,
                        "total_interventions": result.total_interventions,
                        "lead_time": result.evaluation["detection_lead_time"],
                        "first_alert_step": result.evaluation["first_alert_step"],
                    }
                    self.store.insert_run(row, result.evaluation["checks"])
                if budget_exceeded:
                    break
            if budget_exceeded:
                break
        runs = self.store.get_runs(cfg.experiment_id)
        summary = aggregate_metrics(runs)
        summary["experiment_id"] = cfg.experiment_id
        summary["provider_label"] = getattr(provider, "name", cfg.model)
        summary["budget_exceeded"] = budget_exceeded
        summary["generated_at"] = datetime.now(UTC).isoformat()
        self.store.finish_experiment(cfg.experiment_id, json.dumps(summary, sort_keys=True))
        generate_experiment_report(cfg.experiment_id, runs, self.exp_dir)
        return {
            "experiment_id": cfg.experiment_id,
            "runs": len(runs),
            "summary": summary,
            "report": str(self.exp_dir / "report.md"),
        }


def compare_experiments(experiment_ids: list[str], results_dir: Path | None = None) -> dict[str, Any]:
    store = SQLiteStore((results_dir or default_results_dir()) / "recoverbench.db")
    out: dict[str, Any] = {}
    for eid in experiment_ids:
        runs = store.get_runs(eid)
        out[eid] = aggregate_metrics(runs)
    return out
