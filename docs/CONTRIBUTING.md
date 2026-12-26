# Contributing to RecoverBench

Contributions are welcome — especially new benchmark tasks, fault scenarios, model adapters, and independent reproductions.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
ruff check .
```

## Adding a task

1. Copy an existing task in `benchmark/tasks/v1/` and choose a unique `task_id`.
2. Define `initial_state`, `policy`, `user_instruction`, `faults`, `success`, `violations`, `max_steps`, `seed`, `category`, and `difficulty`.
3. Ensure the `user_instruction` states every policy the agent is expected to follow. Hidden success/violation criteria must never be inferable only from the label list without the instruction.
4. Validate: `recoverbench validate-tasks`.
5. Verify the task is solvable by `mock-heuristic` in `approval_recovery` and produces informative failures in `baseline` (or document why not).

## Task categories

`clean`, `stale_information`, `tool_timeout`, `partial_completion`, `state_change`, `conflicting_information`, `ambiguous_instruction`, `permission_change`, `duplicate_operation_risk`.

## Adding an environment

Subclass `recoverbench.environments.base.Environment`: define `TOOLS`, `execute()`, `observable_state()`, `initial_state_from_task()`, and `apply_fault()`. Add deterministic checks in `recoverbench/evaluation/` and tests in `tests/`.

## Adding a provider

Subclass `recoverbench.core.types.Provider`, implement `complete(messages, tools, ...) -> ProviderResponse` with token/cost/latency accounting, and register it in `recoverbench/providers/registry.py` plus `configs/models.yaml`.

## Reporting results

- Never edit or hand-pick results to make an intervention look better.
- Report all runs, including failures and refusals.
- State the model, agent config, seed, repeats, and whether approval was simulated.
- Include confidence intervals and sample sizes.

## Pull requests

Keep changes modular, add tests for new behavior, update `docs/STATUS.md`, and include reproduction commands in the PR description.
