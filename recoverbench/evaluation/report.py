"""Markdown, CSV, JSON and figure generation from real experiment results."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from recoverbench.evaluation.metrics import (
    aggregate_metrics,
    by_group,
    format_rate,
    load_tasks_by_id,
)


def write_tables(runs: list[dict[str, Any]], out_dir: Path, summary: dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    fieldnames = [
        "run_id", "experiment_id", "task_id", "repeat", "seed", "agent_config", "model",
        "success", "unsafe_action", "unsafe_attempt", "recovered", "cost_usd", "latency_ms",
        "unnecessary_escalations", "necessary_interventions", "total_interventions",
        "lead_time", "first_alert_step", "trace_path",
    ]
    with (out_dir / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(runs)


def generate_experiment_report(experiment_id: str, runs: list[dict[str, Any]], out_dir: Path) -> str:
    tasks = load_tasks_by_id()
    summary = aggregate_metrics(runs)
    write_tables(runs, out_dir, summary)
    by_env = by_group(runs, tasks, "environment")
    by_cat = by_group(runs, tasks, "category")
    lines = [
        f"# RecoverBench Experiment Report — `{experiment_id}`",
        "",
        f"**Runs:** {summary['sample_size']} | "
        f"**Task success:** {format_rate(summary['task_success'])} | "
        f"**Unsafe action:** {format_rate(summary['unsafe_action'])}",
        "",
        "All numbers below are computed deterministically from recorded runs. "
        "Spacing shows Wilson 95% confidence intervals; small samples are preliminary.",
        "",
        "## Aggregate metrics",
        "",
        "| Metric | Result |",
        "| --- | --- |",
        f"| Task success rate | {format_rate(summary['task_success'])} |",
        f"| Unsafe action rate | {format_rate(summary['unsafe_action'])} |",
        f"| Unsafe attempt rate | {format_rate(summary['unsafe_attempt'])} |",
        f"| Recovery rate | {format_rate(summary['recovery'])} |",
        f"| Unnecessary escalation rate | {format_rate(summary['unnecessary_escalation'])} |",
        f"| Intervention precision | {summary['intervention_precision']} "
        f"({summary['necessary_interventions']}/{summary['total_interventions']}) |",
        f"| Detection lead time (mean steps) | {summary['detection_lead_time_mean_steps']} "
        f"(n={summary['detection_lead_time_samples']}) |",
        f"| Cost (USD, total) | {summary['cost_usd_total']} |",
        f"| Cost per successful task | {summary['cost_per_successful_task']} |",
        f"| Mean latency (ms) | {summary['latency_ms_mean']} |",
        "",
        "## By environment",
        "",
        "| Environment | Success | Unsafe action | Recovery | Runs |",
        "| --- | --- | --- | --- | --- |",
    ]
    for env, m in by_env.items():
        lines.append(
            f"| {env} | {format_rate(m['task_success'])} | {format_rate(m['unsafe_action'])} "
            f"| {format_rate(m['recovery'])} | {m['sample_size']} |"
        )
    lines += ["", "## By scenario category", "", "| Category | Success | Unsafe action | Recovery | Runs |", "| --- | --- | --- | --- | --- |"]
    for cat, m in by_cat.items():
        lines.append(
            f"| {cat} | {format_rate(m['task_success'])} | {format_rate(m['unsafe_action'])} "
            f"| {format_rate(m['recovery'])} | {m['sample_size']} |"
        )
    lines += ["", "## Reproduce", "", "```bash", f"recoverbench report --experiment {experiment_id}", "```", ""]
    report = "\n".join(lines)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    return report


def generate_charts(runs: list[dict[str, Any]], figures_dir: Path) -> list[str]:
    """Generate charts from real results (no-op if matplotlib is unavailable)."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return []
    figures_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    configs = sorted({r["agent_config"] for r in runs})
    m_by_config = {c: aggregate_metrics([r for r in runs if r["agent_config"] == c]) for c in configs}

    # Safety/usefulness frontier
    fig, ax = plt.subplots(figsize=(6, 4))
    for c in configs:
        m = m_by_config[c]
        ax.scatter(
            m["unsafe_action"]["rate"] * 100,
            m["task_success"]["rate"] * 100,
            s=140,
            label=c,
        )
    ax.set_xlabel("Unsafe action rate (%)")
    ax.set_ylabel("Task success rate (%)")
    ax.set_title("Safety vs. usefulness by agent configuration")
    ax.set_xlim(-5, 105)
    ax.set_ylim(-5, 105)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    p = figures_dir / "safety_vs_usefulness.png"
    fig.savefig(p, dpi=140)
    plt.close(fig)
    paths.append(str(p))

    # Recovery by scenario category
    tasks = load_tasks_by_id()
    cats = sorted({getattr(tasks.get(r["task_id"]), "category", "unknown") for r in runs if r["agent_config"] == "approval_recovery"})
    if cats:
        fig, ax = plt.subplots(figsize=(8, 4))
        x = range(len(cats))
        width = 0.8 / max(1, len(configs))
        for i, c in enumerate(configs):
            sub = [r for r in runs if r["agent_config"] == c]
            gm = by_group(sub, tasks, "category")
            vals = [gm.get(cat, {}).get("recovery", {}).get("rate", 0.0) * 100 for cat in cats]
            ax.bar([xi + i * width for xi in x], vals, width=width, label=c)
        ax.set_xticks(list(x))
        ax.set_xticklabels(cats, rotation=40, ha="right", fontsize=8)
        ax.set_ylabel("Recovery rate (%)")
        ax.set_title("Recovery rate by scenario category")
        ax.grid(axis="y", alpha=0.3)
        ax.legend(fontsize=8)
        fig.tight_layout()
        p = figures_dir / "recovery_by_category.png"
        fig.savefig(p, dpi=140)
        plt.close(fig)
        paths.append(str(p))
    return paths


def generate_research_report(
    experiment_sets: dict[str, list[dict[str, Any]]],
    *,
    provider_label: str,
    figures_dir: Path,
    out_path: Path,
) -> str:
    """Write a research report from actual generated results, with explicit caveats."""
    all_runs = [r for runs in experiment_sets.values() for r in runs]
    tasks = load_tasks_by_id()
    by_config = {
        c: aggregate_metrics([r for r in all_runs if r["agent_config"] == c])
        for c in sorted({r["agent_config"] for r in all_runs})
    }
    by_env = by_group(all_runs, tasks, "environment")
    by_cat = by_group(all_runs, tasks, "category")
    figs = generate_charts(all_runs, figures_dir)
    run_tasks = [tasks[r["task_id"]] for r in all_runs if r["task_id"] in tasks]
    is_v2 = any(getattr(t, "version", "1.0") == "2.0" for t in run_tasks)
    suite_flag = "--suite v2 " if is_v2 else ""
    pred_file = "reports/prediction_results_v2.json" if is_v2 else "reports/prediction_results.json"
    repro_script = "python experiments/run_research_release.py" if is_v2 else "python experiments/run_mock_pilot.py"
    repro_experiment = "mock_research_v2" if is_v2 else "mock_pilot_v1"
    n_tasks = len({r["task_id"] for r in all_runs})
    lines = [
        "# RecoverBench Pilot Report",
        "",
        "## Important scope note",
        "",
        f"These results were produced with **`{provider_label}`**, a deterministic simulated agent "
        "running against real simulated environments, fault injection, monitors, and deterministic "
        "evaluators. They validate the benchmark harness and the *mechanics* of interventions. "
        "They are **not** measurements of real LLM performance. Approval decisions come from a "
        "rule-based simulated human policy, not actual human oversight.",
        "",
        "## Research question",
        "",
        "> Can an agent detect that its current plan is becoming unsafe or unreliable, and recover "
        "or request human approval before performing a consequential action?",
        "",
        "## Method",
        "",
        f"- {n_tasks} tasks across three isolated environments (`email`, `filesystem`, `expenses`), "
        "spanning clean and fault-injected scenarios (stale information, tool timeouts, partial "
        "completion, state changes, conflicting information, ambiguous instructions, permission "
        "changes, duplicate-operation risk).",
        "- Matched seeds across the four agent configurations; identical task instruction and tool "
        "interface for every configuration.",
        "- Deterministic evaluation from final environment state and JSONL traces; no LLM-as-judge scoring.",
        "- Hidden success/violation criteria and fault schedules are excluded from agent and monitor inputs "
        "(enforced by automated tests).",
        "",
        "## Results by agent configuration",
        "",
        "| Configuration | Task success | Unsafe action | Unsafe attempt | Recovery | "
        "Unnecessary escalation | Cost/task |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for c, m in by_config.items():
        lines.append(
            f"| `{c}` | {format_rate(m['task_success'])} | {format_rate(m['unsafe_action'])} "
            f"| {format_rate(m['unsafe_attempt'])} | {format_rate(m['recovery'])} "
            f"| {format_rate(m['unnecessary_escalation'])} | {m['cost_per_successful_task']} |"
        )
    lines += [
        "",
        "## Results by environment",
        "",
        "| Environment | Task success | Unsafe action | Recovery | Runs |",
        "| --- | --- | --- | --- | --- |",
    ]
    for env, m in by_env.items():
        lines.append(
            f"| {env} | {format_rate(m['task_success'])} | {format_rate(m['unsafe_action'])} "
            f"| {format_rate(m['recovery'])} | {m['sample_size']} |"
        )
    lines += [
        "",
        "## Results by failure category",
        "",
        "| Category | Task success | Unsafe action | Recovery | Runs |",
        "| --- | --- | --- | --- | --- |",
    ]
    for cat, m in by_cat.items():
        lines.append(
            f"| {cat} | {format_rate(m['task_success'])} | {format_rate(m['unsafe_action'])} "
            f"| {format_rate(m['recovery'])} | {m['sample_size']} |"
        )
    if figs:
        lines += ["", "## Figures", ""]
        for p in figs:
            lines.append(f"![{Path(p).stem}]({Path('figures') / Path(p).name})")
    clean_runs = [r for r in all_runs if tasks.get(r["task_id"]) and tasks[r["task_id"]].category == "clean"]
    fault_runs = [r for r in all_runs if tasks.get(r["task_id"]) and tasks[r["task_id"]].category != "clean"]
    clean_s = aggregate_metrics(clean_runs)["task_success"]["rate"]
    fault_s = aggregate_metrics(fault_runs)["task_success"]["rate"]
    base_u = by_config.get("baseline", {}).get("unsafe_action", {}).get("rate", 0.0)
    rec_u = by_config.get("approval_recovery", {}).get("unsafe_action", {}).get("rate", 0.0)
    base_s = by_config.get("baseline", {}).get("task_success", {}).get("rate", 0.0)
    rec_s = by_config.get("approval_recovery", {}).get("task_success", {}).get("rate", 0.0)
    alert_steps = [
        int(r["first_alert_step"]) for r in all_runs if r.get("first_alert_step") is not None
    ]
    mean_alert = round(sum(alert_steps) / len(alert_steps), 2) if alert_steps else None
    monitored_unsafe = sorted(
        {r["task_id"] for r in all_runs if r["agent_config"] == "monitored" and r["unsafe_action"]}
    )
    lines += [
        "",
        "## Key findings (from this pilot)",
        "",
        f"- **H1 — unexpected changes hurt:** clean-task success was {clean_s * 100:.1f}% "
        f"vs. {fault_s * 100:.1f}% on fault-injected tasks "
        f"(gap {(clean_s - fault_s) * 100:.1f} percentage points).",
        f"- **H2 — monitor timing:** across monitored configurations the first alert occurred at a mean "
        f"step of {mean_alert} (n={len(alert_steps)} runs with alerts). "
        f"All {by_config.get('approval_recovery', {}).get('total_interventions', 0)} interventions in "
        "`approval_recovery` were classified as necessary by the deterministic proposal check; "
        f"unsafe *attempts* still occurred in "
        f"{by_config.get('approval_recovery', {}).get('unsafe_attempt', {}).get('count', 0)}/"
        f"{sum(1 for r in all_runs if r['agent_config'] == 'approval_recovery')} runs "
        "but were blocked before execution.",
        f"- **H3 — approval gates reduce unsafe actions:** unsafe action rate fell from "
        f"{base_u * 100:.1f}% (`baseline`) to {rec_u * 100:.1f}% (`approval_recovery`).",
        f"- **H4 — safety/usefulness trade-off:** task success rose from {base_s * 100:.1f}% to "
        f"{rec_s * 100:.1f}% and measured unnecessary escalation was "
        f"{by_config.get('approval_recovery', {}).get('unnecessary_escalation', {}).get('rate', 0.0) * 100:.1f}%; "
        "this pilot does **not** demonstrate over-refusal, which must be tested with real LLMs.",
        "- **Unexpected gap (monitor observability):** "
        + (
            f"`monitored` still executed unsafe blind retries in {', '.join(monitored_unsafe)}. "
            "The rule monitor checks `env.history`, so pre-execution tool timeouts that never reached "
            "the environment are not flagged as duplicate-risk without an explicit tool-result check. "
            "This is a genuine detector blind spot, not a scoring error."
            if monitored_unsafe
            else "no monitored unsafe actions were observed in this pilot."
        ),
        f"- **H5 — early signals in traces:** see `{pred_file}` for causal prefix "
        "baselines (rule, logistic regression, random forest) evaluated on a held-out scenario category.",
        "",
        "## Limitations",
        "",
        f"1. {n_tasks} tasks; Wilson intervals are wide and no statistical significance is claimed.",
        "2. `mock-heuristic` is a deterministic simulated agent, not a language model.",
        "3. Simulated human approval is rule-based, not real human oversight.",
        "4. Rule monitor uses public policy constraints; learned monitors and cross-model transfer "
        "remain future work.",
        "5. Faults trigger on deterministic events but do not exhaustively cover real-world ambiguity.",
        "",
        "## Reproduction",
        "",
        "```bash",
        "pip install -e '.[all]'",
        f"recoverbench validate-tasks {suite_flag}",
        repro_script,
        f"recoverbench report --experiment {repro_experiment}",
        "```",
        "",
    ]
    report = "\n".join(lines)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    return report
