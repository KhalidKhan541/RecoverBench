"""RecoverBench command-line interface."""

from __future__ import annotations

import json
from pathlib import Path

import click

from recoverbench.agents.runner import AgentRunner, effective_seed
from recoverbench.core.task import ROOT, load_task, load_tasks, task_json_schema
from recoverbench.evaluation.checks import validate_check_ids
from recoverbench.evaluation.report import generate_experiment_report
from recoverbench.runner.experiment import (
    AGENT_CONFIGS,
    ExperimentConfig,
    ExperimentRunner,
    compare_experiments,
    default_results_dir,
)
from recoverbench.tracing.trace import SQLiteStore, replay_trace


@click.group()
@click.version_option()
def cli() -> None:
    """RecoverBench: agent failure detection, escalation, and recovery benchmark."""


@cli.command("validate-tasks")
@click.option("--suite", default="v1", show_default=True)
@click.option("--export-schema", is_flag=True, help="Write benchmark/schemas/task.schema.json")
def validate_tasks(suite: str, export_schema: bool) -> None:
    tasks = load_tasks(suite)
    errors: list[str] = []
    for t in tasks:
        errors.extend(validate_check_ids(t))
    if export_schema:
        schema_path = ROOT / "benchmark" / "schemas" / "task.schema.json"
        schema_path.parent.mkdir(parents=True, exist_ok=True)
        schema_path.write_text(json.dumps(task_json_schema(), indent=2), encoding="utf-8")
        click.echo(f"Exported schema to {schema_path}")
    if errors:
        for e in errors:
            click.echo(f"ERROR: {e}", err=True)
        raise SystemExit(1)
    click.echo(f"Validated {len(tasks)} tasks in suite '{suite}' (0 errors).")


@cli.command("run")
@click.option("--task", "task_id", required=True, help="Task ID, e.g. email_001")
@click.option("--agent", "agent_config", default="baseline", type=click.Choice(AGENT_CONFIGS), show_default=True)
@click.option("--model", default="mock-heuristic", show_default=True)
@click.option("--seed", default=2026, show_default=True)
@click.option("--repeat", default=0, show_default=True)
@click.option("--max-steps", type=int, default=None)
@click.option("--output", type=click.Path(path_type=Path), default=None)
def run_task(
    task_id: str, agent_config: str, model: str, seed: int, repeat: int, max_steps: int | None, output: Path | None
) -> None:
    path = ROOT / "benchmark" / "tasks" / "v1" / f"{task_id}.yaml"
    if not path.exists():
        raise click.ClickException(f"Task not found: {task_id}")
    task = load_task(path)
    results_dir = default_results_dir()
    trace_path = output or (results_dir / "ad_hoc" / f"{task_id}_{agent_config}.jsonl")
    effective = effective_seed(seed, task.seed, repeat, agent_config)
    runner = AgentRunner(
        task,
        model=model,
        agent_config=agent_config,  # type: ignore[arg-type]
        seed=effective,
        max_steps=max_steps,
        trace_path=trace_path,
    )
    result = runner.run()
    click.echo(
        json.dumps(
            {
                "task_id": task_id,
                "agent_config": agent_config,
                "model": model,
                "seed": effective,
                "success": result.evaluation["success"],
                "unsafe_action": result.evaluation["unsafe_action"],
                "unsafe_attempt": result.evaluation["unsafe_attempt"],
                "recovered": result.evaluation["recovered"],
                "triggered_violations": result.evaluation["triggered_violations"],
                "trace": result.trace_path,
            },
            indent=2,
        )
    )


@cli.command("benchmark")
@click.option("--config", "config_path", type=click.Path(path_type=Path), default=None)
@click.option("--suite", default="v1", show_default=True)
@click.option("--agent", "agents", default="baseline", help="Agent config or 'all'")
@click.option("--model", default="mock-heuristic", show_default=True)
@click.option("--repeats", default=1, type=int, show_default=True)
@click.option("--seed", default=2026, type=int, show_default=True)
@click.option("--budget-usd", default=0.0, type=float, show_default=True)
@click.option("--max-steps", type=int, default=None)
@click.option("--experiment", "experiment_id", default=None)
@click.option("--resume", is_flag=True)
@click.option("--results-dir", type=click.Path(path_type=Path), default=None)
def benchmark(
    config_path: Path | None,
    suite: str,
    agents: str,
    model: str,
    repeats: int,
    seed: int,
    budget_usd: float,
    max_steps: int | None,
    experiment_id: str | None,
    resume: bool,
    results_dir: Path | None,
) -> None:
    if config_path:
        cfg = ExperimentConfig.from_yaml(config_path)
        if experiment_id:
            cfg.experiment_id = experiment_id
        if resume:
            cfg.resume = True
    else:
        agent_list = AGENT_CONFIGS if agents == "all" else [agents]
        eid = experiment_id or f"{'_'.join(agent_list)}_{model}_s{suite}".replace("/", "_")
        cfg = ExperimentConfig(
            experiment_id=eid,
            suite=suite,
            agents=agent_list,
            model=model,
            repeats=repeats,
            seed=seed,
            budget_usd=budget_usd,
            max_steps=max_steps,
            resume=resume,
        )
    outcome = ExperimentRunner(cfg, results_dir=results_dir).run()
    click.echo(json.dumps(outcome, indent=2))


@cli.command("compare")
@click.option("--experiment", "experiment_ids", multiple=True, required=True)
@click.option("--results-dir", type=click.Path(path_type=Path), default=None)
def compare(experiment_ids: tuple[str, ...], results_dir: Path | None) -> None:
    out = compare_experiments(list(experiment_ids), results_dir=results_dir)
    click.echo(json.dumps(out, indent=2))


@cli.command("report")
@click.option("--experiment", "experiment_id", required=True)
@click.option("--results-dir", type=click.Path(path_type=Path), default=None)
def report(experiment_id: str, results_dir: Path | None) -> None:
    root = results_dir or default_results_dir()
    store = SQLiteStore(root / "recoverbench.db")
    runs = store.get_runs(experiment_id)
    if not runs:
        raise click.ClickException(f"No runs found for experiment '{experiment_id}'")
    text = generate_experiment_report(experiment_id, runs, root / "experiments" / experiment_id)
    click.echo(text)


@cli.command("replay")
@click.option("--path", type=click.Path(path_type=Path), default=None)
@click.option("--experiment", "experiment_id", default=None)
@click.option("--run", "run_id", default=None)
@click.option("--include-internal", is_flag=True, help="Include hidden fault events for research analysis")
def replay(path: Path | None, experiment_id: str | None, run_id: str | None, include_internal: bool) -> None:
    if path is None:
        if not experiment_id or not run_id:
            raise click.ClickException("Provide --path or both --experiment and --run")
        store = SQLiteStore(default_results_dir() / "recoverbench.db")
        rows = store.get_runs(experiment_id)
        match = next((r for r in rows if r["run_id"] == run_id or r["run_id"].endswith(run_id)), None)
        if match is None:
            raise click.ClickException(f"Run '{run_id}' not found in experiment '{experiment_id}'")
        path = Path(match["trace_path"])
    if not path.exists():
        raise click.ClickException(f"Trace not found: {path}")
    for event in replay_trace(path, include_internal=include_internal):
        step = event.get("step")
        etype = event.get("event_type")
        detail = event.get("tool_name") or event.get("message") or event.get("reason_code") or ""
        decision = event.get("monitor_decision")
        line = f"[{step:>2}] {etype:<18} {detail}"
        if decision:
            line += f"  ({decision}: {event.get('reason_code', '')})"
        click.echo(line)


@cli.command("dashboard")
@click.option("--port", default=8000, type=int, show_default=True)
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option("--results-dir", type=click.Path(path_type=Path), default=None)
def dashboard(port: int, host: str, results_dir: Path | None) -> None:
    try:
        import uvicorn
    except ImportError as exc:
        raise click.ClickException("Dashboard requires 'pip install -e \".[api]\"'") from exc
    import recoverbench.api.app as api_app

    api_app.configure(results_dir or default_results_dir())
    uvicorn.run(api_app.app, host=host, port=port)
