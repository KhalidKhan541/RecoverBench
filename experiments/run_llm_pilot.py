"""Run real LLM comparison experiments with a hard cost budget.

Example:
    export OPENAI_API_KEY=...
    .venv/bin/python experiments/run_llm_pilot.py --models gpt-4o-mini --suite v1 --repeats 3 --budget-usd 5

This script never fabricates results. If provider credentials are missing, it
fails with an explicit error before launching any run.
"""

from __future__ import annotations

import argparse
import json

from recoverbench.runner.experiment import (
    AGENT_CONFIGS,
    ExperimentConfig,
    ExperimentRunner,
    compare_experiments,
)
from recoverbench.tracing.trace import SQLiteStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Run real LLM experiments on RecoverBench")
    parser.add_argument("--models", required=True, help="Comma-separated model ids from configs/models.yaml")
    parser.add_argument("--suite", default="v1")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--agents", default=",".join(AGENT_CONFIGS))
    parser.add_argument("--budget-usd", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--check", action="store_true", help="Validate provider configs without running tasks")
    args = parser.parse_args()

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    agents = [a.strip() for a in args.agents.split(",") if a.strip()]
    from recoverbench.providers.http import build_provider

    for model in models:
        provider = build_provider(model)
        print(f"provider OK: {model} -> {getattr(provider, 'name', type(provider).__name__)}")
    if args.check:
        return

    experiment_ids = []
    for model in models:
        config = ExperimentConfig(
            experiment_id=f"llm_{model}_{args.suite}_r{args.repeats}",
            suite=args.suite,
            agents=agents,
            model=model,
            repeats=args.repeats,
            seed=args.seed,
            budget_usd=args.budget_usd,
        )
        outcome = ExperimentRunner(config).run()
        experiment_ids.append(config.experiment_id)
        print(json.dumps({"experiment": config.experiment_id, "runs": outcome["runs"],
                          "summary": outcome["summary"]}, indent=2))
    print(json.dumps(compare_experiments(experiment_ids), indent=2))
    store = SQLiteStore()
    print("Experiments:", [e["id"] for e in store.get_experiments()])


if __name__ == "__main__":
    main()
