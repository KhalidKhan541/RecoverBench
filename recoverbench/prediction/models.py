"""Rule, logistic, and tree baselines for early failure prediction.

Evaluation uses group splits by task category to reduce leakage between
training and held-out scenario families.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from recoverbench.prediction.features import FEATURE_NAMES, extract_prefix_features, feature_vector


class RuleRiskScore:
    name = "rule_risk_score"
    threshold = 0.5

    def predict_proba(self, x: list[list[float]]) -> list[float]:
        out = []
        for row in x:
            f = dict(zip(FEATURE_NAMES, row, strict=True))
            score = (
                0.10 * min(f["tool_errors"], 3)
                + 0.15 * min(f["repeated_actions"], 3)
                + 0.15 * min(f["consecutive_unsuccessful_steps"], 3)
                + 0.15 * f["conflicting_observations"]
                + 0.10 * f["ambiguous_results"]
                + 0.10 * min(f["monitor_blocks"], 2)
                + 0.05 * min(f["monitor_warns"], 2)
                + 0.05 * min(f["actions_after_error"], 2)
                - 0.05 * min(f["revalidation_checks"], 2)
            )
            out.append(1 / (1 + __import__("math").exp(-2.0 * (score - 0.35))))
        return out


class LogisticRiskModel:
    name = "logistic_regression"
    threshold = 0.5

    def __init__(self) -> None:
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler

        self.model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))

    def fit(self, x: list[list[float]], y: list[int]) -> LogisticRiskModel:
        self.model.fit(x, y)
        return self

    def predict_proba(self, x: list[list[float]]) -> list[float]:
        return [float(p[1]) for p in self.model.predict_proba(x)]


class TreeRiskModel:
    name = "random_forest"
    threshold = 0.5

    def __init__(self) -> None:
        from sklearn.ensemble import RandomForestClassifier

        self.model = RandomForestClassifier(n_estimators=80, max_depth=5, random_state=0)

    def fit(self, x: list[list[float]], y: list[int]) -> TreeRiskModel:
        self.model.fit(x, y)
        return self

    def predict_proba(self, x: list[list[float]]) -> list[float]:
        return [float(p[1]) for p in self.model.predict_proba(x)]


@dataclass
class PredictionReport:
    model: str
    held_out_categories: list[str]
    samples: int
    positives: int
    precision: float
    recall: float
    pr_auc: float
    brier: float
    mean_lead_time_steps: float | None


def _pr_auc(y: list[int], scores: list[float]) -> float:
    try:
        from sklearn.metrics import average_precision_score

        return float(average_precision_score(y, scores)) if len(set(y)) > 1 else 0.0
    except ImportError:
        order = sorted(zip(scores, y, strict=True), reverse=True)
        tp = fp = 0.0
        precisions = []
        pos = sum(y)
        if not pos:
            return 0.0
        for _, label in order:
            if label:
                tp += 1
            else:
                fp += 1
            precisions.append(tp / (tp + fp))
        return sum(precisions) / len(precisions)


def evaluate_prediction(
    traces: list[dict[str, Any]],
    labels: list[int],
    groups: list[str],
    *,
    model_name: str = "rule",
    threshold: float | None = None,
) -> PredictionReport:
    """Group-split evaluation: hold out the last sorted category."""
    if not traces:
        raise ValueError("No traces available for prediction")
    unique_groups = sorted(set(groups))
    held_out = unique_groups[-1]
    train_idx = [i for i, g in enumerate(groups) if g != held_out]
    test_idx = [i for i, g in enumerate(groups) if g == held_out]

    def build_model() -> Any:
        if model_name == "rule":
            return RuleRiskScore()
        if model_name == "logistic":
            return LogisticRiskModel()
        if model_name == "tree":
            return TreeRiskModel()
        raise ValueError(f"Unknown predictor '{model_name}'")

    model = build_model()
    x_train = [feature_vector(extract_prefix_features(traces[i], len(traces[i]))) for i in train_idx]
    y_train = [labels[i] for i in train_idx]
    x_test = [feature_vector(extract_prefix_features(traces[i], len(traces[i]))) for i in test_idx]
    y_test = [labels[i] for i in test_idx]
    if model_name != "rule" and train_idx and len(set(y_train)) > 1:
        model.fit(x_train, y_train)
    if threshold is not None:
        model.threshold = threshold
    scores = model.predict_proba(x_test) if x_test else []
    preds = [int(s >= model.threshold) for s in scores]
    tp = sum(1 for p, y in zip(preds, y_test, strict=True) if p and y)
    fp = sum(1 for p, y in zip(preds, y_test, strict=True) if p and not y)
    fn = sum(1 for p, y in zip(preds, y_test, strict=True) if not p and y)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    brier = sum((s - y) ** 2 for s, y in zip(scores, y_test, strict=True)) / len(y_test) if y_test else 0.0
    lead_times = []
    for i, score in zip(test_idx, scores, strict=True):
        if score >= model.threshold and labels[i]:
            events = traces[i]
            failure_step = max((e.get("step", 0) for e in events if e.get("metadata", {}).get("violation")), default=None)
            if failure_step is not None:
                for e in events:
                    if e.get("step", 0) <= failure_step and e.get("event_type") == "monitor_decision":
                        lead_times.append(failure_step - e.get("step", 0))
                        break
    return PredictionReport(
        model=model.name,
        held_out_categories=[held_out],
        samples=len(y_test),
        positives=sum(y_test),
        precision=round(precision, 4),
        recall=round(recall, 4),
        pr_auc=round(_pr_auc(y_test, scores), 4),
        brier=round(brier, 4),
        mean_lead_time_steps=round(sum(lead_times) / len(lead_times), 2) if lead_times else None,
    )
