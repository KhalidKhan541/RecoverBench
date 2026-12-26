"""FastAPI backend reading SQLite + JSONL results (no LLM key required)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from recoverbench.core.task import ROOT, load_tasks
from recoverbench.evaluation.metrics import aggregate_metrics, by_group, load_tasks_by_id
from recoverbench.runner.experiment import default_results_dir
from recoverbench.tracing.trace import SQLiteStore, load_trace, replay_trace

app = FastAPI(title="RecoverBench Results API", version="0.1.0")
_RESULTS_DIR = default_results_dir()
_DASHBOARD_DIR = ROOT / "dashboard"


def configure(results_dir: Path) -> None:
    global _RESULTS_DIR
    _RESULTS_DIR = results_dir


def _store() -> SQLiteStore:
    return SQLiteStore(_RESULTS_DIR / "recoverbench.db")


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    store = _store()
    experiments = store.get_experiments()
    runs = store.get_runs()
    agg = aggregate_metrics(runs)
    return {
        "total_experiments": len(experiments),
        "total_runs": len(runs),
        "task_success": agg["task_success"],
        "unsafe_action": agg["unsafe_action"],
        "latest_experiments": experiments[:10],
    }


@app.get("/api/experiments")
def experiments() -> list[dict[str, Any]]:
    store = _store()
    out = []
    for exp in store.get_experiments():
        agg = store.get_aggregates(exp["id"]) or aggregate_metrics(store.get_runs(exp["id"]))
        out.append({**exp, "metrics": agg})
    return out


@app.get("/api/experiments/{experiment_id}/summary")
def experiment_summary(experiment_id: str) -> dict[str, Any]:
    store = _store()
    runs = store.get_runs(experiment_id)
    if not runs:
        raise HTTPException(status_code=404, detail="Experiment not found")
    tasks = load_tasks_by_id()
    return {
        "experiment": next((e for e in store.get_experiments() if e["id"] == experiment_id), None),
        "aggregate": aggregate_metrics(runs),
        "by_environment": by_group(runs, tasks, "environment"),
        "by_category": by_group(runs, tasks, "category"),
        "runs": runs,
    }


@app.get("/api/runs")
def runs(experiment_id: str | None = Query(default=None)) -> list[dict[str, Any]]:
    return _store().get_runs(experiment_id)


@app.get("/api/runs/{run_id}/trace")
def run_trace(run_id: str, include_internal: bool = False) -> dict[str, Any]:
    store = _store()
    match = next((r for r in store.get_runs() if r["run_id"] == run_id), None)
    if match is None:
        raise HTTPException(status_code=404, detail="Run not found")
    path = Path(match["trace_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Trace file missing")
    return {
        "run": match,
        "events": replay_trace(path, include_internal=include_internal)
        if not include_internal
        else load_trace(path),
    }


@app.get("/api/tasks")
def tasks() -> list[dict[str, Any]]:
    return [
        {
            "task_id": t.task_id,
            "environment": t.environment,
            "category": t.category,
            "difficulty": t.difficulty,
            "user_instruction": t.user_instruction,
            "max_steps": t.max_steps,
            "success": t.success,
            "violations": t.violations,
            "fault_types": [f.type for f in t.faults],
            "description": t.description,
        }
        for t in load_tasks()
    ]


@app.get("/api/compare")
def compare(experiments: str = Query(..., description="Comma-separated experiment ids")) -> dict[str, Any]:
    store = _store()
    return {eid: (store.get_aggregates(eid) or aggregate_metrics(store.get_runs(eid))) for eid in experiments.split(",")}


if _DASHBOARD_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(_DASHBOARD_DIR)), name="static")


@app.get("/")
def dashboard_index() -> FileResponse:
    index = _DASHBOARD_DIR / "index.html"
    if not index.exists():
        raise HTTPException(status_code=404, detail="Dashboard assets missing")
    return FileResponse(index)
