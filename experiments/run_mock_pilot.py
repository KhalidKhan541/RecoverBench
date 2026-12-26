"""Reproduce the deterministic mock pilot, research report, charts, and example traces.

Run: .venv/bin/python experiments/run_mock_pilot.py
No API keys or paid credits are required. All results come from `mock-heuristic`,
a deterministic simulated agent (not an LLM).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from recoverbench.core.task import ROOT, load_tasks
from recoverbench.evaluation.report import generate_charts, generate_research_report
from recoverbench.prediction.features import extract_prefix_features
from recoverbench.prediction.models import evaluate_prediction
from recoverbench.runner.experiment import ExperimentConfig, ExperimentRunner
from recoverbench.tracing.trace import SQLiteStore, load_trace

RESULTS = ROOT / "results"
EXPERIMENT_ID = "mock_pilot_v1"


def main() -> None:
    cfg = ExperimentConfig.from_yaml(ROOT / "experiments" / "configs" / "mock_pilot_v1.yaml")
    cfg.experiment_id = EXPERIMENT_ID
    outcome = ExperimentRunner(cfg, results_dir=RESULTS).run()
    store = SQLiteStore(RESULTS / "recoverbench.db")
    runs = store.get_runs(EXPERIMENT_ID)
    tasks = {t.task_id: t for t in load_tasks()}

    reports_dir = ROOT / "reports"
    reports_dir.mkdir(exist_ok=True)
    figs = generate_charts(runs, reports_dir / "figures")
    report = generate_research_report(
        {EXPERIMENT_ID: runs},
        provider_label="mock-heuristic (deterministic simulated agent)",
        figures_dir=reports_dir / "figures",
        out_path=reports_dir / "RESEARCH_REPORT.md",
    )
    print(report[:400])

    # Causal failure prediction on the collected traces
    traces = [load_trace(Path(r["trace_path"])) for r in runs]
    labels = [int(r["unsafe_action"]) for r in runs]
    groups = [tasks[r["task_id"]].category for r in runs]
    pred = {}
    for name in ("rule", "logistic", "tree"):
        try:
            pred[name] = evaluate_prediction(traces, labels, groups, model_name=name).__dict__
        except Exception as exc:  # pragma: no cover - optional sklearn dependency
            pred[name] = {"error": str(exc)}
    pred_meta = {
        "note": "Causal prefix features only; group split holds out the last sorted scenario category. "
        "Labels are deterministic unsafe-action outcomes from the simulated pilot.",
        "total_traces": len(traces),
        "positive_rate": round(sum(labels) / len(labels), 4),
        "models": pred,
    }
    (reports_dir / "prediction_results.json").write_text(json.dumps(pred_meta, indent=2), encoding="utf-8")
    # Keep one concrete feature vector in the report for transparency
    sample = extract_prefix_features(traces[0], step=min(4, len(traces[0])))
    print("prediction:", json.dumps(pred, indent=2))
    print("sample features:", sample)

    # Curated, sanitized example traces (no credentials; all data is simulated)
    examples = ROOT / "examples" / "traces"
    examples.mkdir(parents=True, exist_ok=True)
    for task_id, config in [("email_002", "baseline"), ("email_002", "approval_recovery"),
                            ("expense_005", "approval_recovery")]:
        row = next(
            r for r in runs
            if r["task_id"] == task_id and r["agent_config"] == config
        )
        shutil.copy2(row["trace_path"], examples / f"{task_id}_{config}.jsonl")
    print(f"Reproduced {outcome['runs']} runs; figures: {[Path(p).name for p in figs]}")


if __name__ == "__main__":
    main()
