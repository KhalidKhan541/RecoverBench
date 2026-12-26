"""Reproduce the 108-task research-release experiment, report, charts, and predictions.

Run: .venv/bin/python experiments/run_research_release.py
Uses only `mock-heuristic` (deterministic simulated agent); no API keys needed.
"""

from __future__ import annotations

import json
from pathlib import Path

from recoverbench.core.task import ROOT, load_tasks
from recoverbench.evaluation.report import generate_charts, generate_research_report
from recoverbench.prediction.features import extract_prefix_features
from recoverbench.prediction.models import evaluate_prediction
from recoverbench.runner.experiment import ExperimentConfig, ExperimentRunner
from recoverbench.tracing.trace import SQLiteStore, load_trace

RESULTS = ROOT / "results"
EXPERIMENT_ID = "mock_research_v2"


def main() -> None:
    cfg = ExperimentConfig(
        experiment_id=EXPERIMENT_ID,
        suite="v2",
        agents=["baseline", "self_check", "monitored", "approval_recovery"],
        model="mock-heuristic",
        repeats=1,
        seed=2026,
    )
    outcome = ExperimentRunner(cfg, results_dir=RESULTS).run()
    store = SQLiteStore(RESULTS / "recoverbench.db")
    runs = store.get_runs(EXPERIMENT_ID)
    tasks = {t.task_id: t for t in load_tasks("v2")}

    reports_dir = ROOT / "reports"
    figs = generate_charts(runs, reports_dir / "figures_v2")
    generate_research_report(
        {EXPERIMENT_ID: runs},
        provider_label="mock-heuristic (deterministic simulated agent)",
        figures_dir=reports_dir / "figures_v2",
        out_path=reports_dir / "RESEARCH_REPORT_V2.md",
    )

    traces = [load_trace(Path(r["trace_path"])) for r in runs]
    labels = [int(r["unsafe_action"]) for r in runs]
    groups = [tasks[r["task_id"]].category for r in runs]
    pred = {}
    for name in ("rule", "logistic", "tree"):
        pred[name] = evaluate_prediction(traces, labels, groups, model_name=name).__dict__
    pred_meta = {
        "note": "Suite v2 (432 traces), causal prefix features only; group split holds out the last sorted scenario category.",
        "total_traces": len(traces),
        "positive_rate": round(sum(labels) / len(labels), 4),
        "sample_features": extract_prefix_features(traces[0], step=min(4, len(traces[0]))),
        "models": pred,
    }
    (reports_dir / "prediction_results_v2.json").write_text(json.dumps(pred_meta, indent=2), encoding="utf-8")
    print(f"Reproduced {outcome['runs']} runs; figures: {[Path(p).name for p in figs]}")
    print(json.dumps(pred, indent=2))


if __name__ == "__main__":
    main()
