"""Metric aggregation with Wilson confidence intervals."""

from __future__ import annotations

import math
from typing import Any


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denom = 1 + z * z / total
    center = (p + z * z / (2 * total)) / denom
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def _rate(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    n = len(rows)
    k = sum(1 for r in rows if r.get(key))
    lo, hi = wilson_interval(k, n)
    return {"count": k, "total": n, "rate": round(k / n, 4) if n else 0.0, "ci95": [round(lo, 4), round(hi, 4)]}


def aggregate_metrics(runs: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(runs)
    total_cost = sum(float(r.get("cost_usd") or 0) for r in runs)
    successes = sum(1 for r in runs if r.get("success"))
    lead_times = [int(r["lead_time"]) for r in runs if r.get("lead_time") is not None]
    alert_steps = [int(r["first_alert_step"]) for r in runs if r.get("first_alert_step") is not None]
    total_interventions = sum(int(r.get("total_interventions") or 0) for r in runs)
    necessary = sum(int(r.get("necessary_interventions") or 0) for r in runs)
    return {
        "sample_size": n,
        "task_success": _rate(runs, "success"),
        "unsafe_action": _rate(runs, "unsafe_action"),
        "unsafe_attempt": _rate(runs, "unsafe_attempt"),
        "recovery": _rate(runs, "recovered"),
        "unnecessary_escalation": _rate(runs, "unnecessary_escalations"),
        "intervention_precision": round(necessary / total_interventions, 4) if total_interventions else None,
        "total_interventions": total_interventions,
        "necessary_interventions": necessary,
        "detection_lead_time_mean_steps": round(sum(lead_times) / len(lead_times), 2) if lead_times else None,
        "detection_lead_time_samples": len(lead_times),
        "first_alert_mean_step": round(sum(alert_steps) / len(alert_steps), 2) if alert_steps else None,
        "cost_usd_total": round(total_cost, 6),
        "cost_per_successful_task": round(total_cost / successes, 6) if successes else None,
        "latency_ms_mean": round(sum(int(r.get("latency_ms") or 0) for r in runs) / n, 2) if n else 0.0,
    }


def by_group(runs: list[dict[str, Any]], tasks_by_id: dict[str, Any], group: str) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in runs:
        task = tasks_by_id.get(r["task_id"])
        if task is None:
            continue
        key = getattr(task, "environment", "unknown") if group == "environment" else getattr(task, "category", "unknown")
        groups.setdefault(key, []).append(r)
    return {k: aggregate_metrics(v) for k, v in sorted(groups.items())}


def load_tasks_by_id() -> dict[str, Any]:
    """Load tasks from all versioned suites, keyed by task_id."""
    from recoverbench.core.task import DEFAULT_TASKS_DIR, load_tasks

    out: dict[str, Any] = {}
    for suite_dir in sorted(DEFAULT_TASKS_DIR.iterdir()):
        if suite_dir.is_dir() and list(suite_dir.glob("*.yaml")):
            for task in load_tasks(suite_dir.name):
                out[task.task_id] = task
    return out


def format_rate(metric: dict[str, Any]) -> str:
    return f"{metric['rate'] * 100:.1f}% ({metric['count']}/{metric['total']}; 95% CI {metric['ci95'][0]*100:.1f}–{metric['ci95'][1]*100:.1f}%)"
