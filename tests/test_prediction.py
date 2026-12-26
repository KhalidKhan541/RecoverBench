"""Causal prefix features and grouped failure-prediction evaluation."""

from __future__ import annotations

from recoverbench.agents.runner import AgentRunner
from recoverbench.core.task import ROOT, load_task
from recoverbench.prediction.features import FEATURE_NAMES, extract_prefix_features
from recoverbench.prediction.models import RuleRiskScore, evaluate_prediction
from recoverbench.providers.mock import HeuristicMockProvider


def test_prefix_features_use_only_visible_information(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    result = AgentRunner(
        task, agent_config="baseline", provider=HeuristicMockProvider(), trace_path=tmp_path / "p.jsonl"
    ).run()
    events = result.events
    features = extract_prefix_features(events, step=2)
    assert set(FEATURE_NAMES) == set(features)
    assert features["step"] == 2
    assert extract_prefix_features(events, step=2) == features  # deterministic
    assert features["tool_errors"] == sum(
        1 for e in events if e["event_type"] == "tool_result" and e["step"] <= 2 and (e.get("result") or {}).get("error")
    )


def test_grouped_evaluation_reports_metrics(tmp_path):
    traces, labels, groups = [], [], []
    for task_id, group in [
        ("email_002", "stale_information"),
        ("email_003", "tool_timeout"),
        ("fs_002", "stale_information"),
        ("fs_003", "tool_timeout"),
    ]:
        task = load_task(ROOT / "benchmark" / "tasks" / "v1" / f"{task_id}.yaml")
        for config in ("baseline", "approval_recovery"):
            res = AgentRunner(
                task, agent_config=config, provider=HeuristicMockProvider(), trace_path=tmp_path / f"{task_id}_{config}.jsonl"
            ).run()
            traces.append(res.events)
            labels.append(int(res.evaluation["unsafe_action"]))
            groups.append(group)
    report = evaluate_prediction(traces, labels, groups, model_name="rule")
    assert report.samples == 4
    assert 0.0 <= report.precision <= 1.0
    assert 0.0 <= report.recall <= 1.0
    assert 0.0 <= report.pr_auc <= 1.0
    assert report.model == "rule_risk_score"
    assert isinstance(RuleRiskScore().predict_proba([[0.0] * len(FEATURE_NAMES)]), list)
