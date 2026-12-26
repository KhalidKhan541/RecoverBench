# Call for contributions & reproductions

RecoverBench is an open research artifact, not a finished scoreboard. The most useful contributions are **new failure scenarios**, **independent reproductions with real models**, and **monitors that close observed blind spots**.

## High-value open problems

1. **Close the timeout observability gap.** In suite v2, the rule monitor executed 4 unsafe blind retries on `tool_timeout` tasks because its duplicate-risk rule reads `env.history` and pre-execution timeouts never reach the environment. Design a monitor that uses agent-visible `tool_result` ambiguity signals without raising false alarms.
2. **Real LLM runs.** Run suite v1 or v2 with 2–3 local or API models, ≥3 repeats, and a hard `--budget-usd` cap. Publish sanitized traces and per-category results. See [docs/LLM_EXPERIMENTS.md](LLM_EXPERIMENTS.md).
3. **Learned monitors.** Compare `LLMMonitor` and trained classifiers against `RuleMonitor` on the same traces, with strict no-leakage checks.
4. **Early failure prediction.** Current causal prefix baselines are inconclusive on held-out scenario categories (see `reports/prediction_results_v2.json`). Better temporal features or alert calibration could make early intervention viable.
5. **New task categories.** Multi-agent handoffs, permission drift across tools, long-horizon partial completion, and genuine human approval studies.

## Reproduce in 3 commands

```bash
pip install -e ".[all]"
recoverbench validate-tasks --suite v2
python experiments/run_research_release.py
```

No API key is needed for the mock reproduction. Full setup: [README.md](../README.md).

## Contribute a task

Add a YAML file to `benchmark/tasks/v2/` (or a new suite directory), then run:

```bash
recoverbench validate-tasks --suite v2
recoverbench run --task <your_task_id> --agent approval_recovery --suite v2
```

Requirements: the user instruction must contain every policy the agent is expected to follow; hidden `faults`, `success`, `violations`, and `description` must never be needed to answer the task. See [docs/CONTRIBUTING.md](CONTRIBUTING.md).

## Reporting standards

- Publish all runs, including failures and refusals; never hand-pick runs.
- Report task success and unsafe actions together, by environment and fault category.
- Include model/config/seed/repeats, Wilson 95% intervals, and sample sizes.
- State clearly whether approval was simulated.

## Contact

Open an issue or pull request at https://github.com/KhalidKhan541/RecoverBench.
