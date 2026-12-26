# RecoverBench — Progress Checklist

Legend: `[x]` complete, `[~]` partial, `[ ]` not started.

## Milestone 1 — Benchmark foundation

- [x] Pydantic task schema and task validation CLI (`recoverbench validate-tasks [--suite v2]`)
- [x] Email simulated environment (deterministic state transitions)
- [x] Deterministic fault injection engine (event-triggered, seeded)
- [x] Deterministic evaluator and metric computation (Wilson 95% intervals)
- [x] Scripted mock agent for evaluator testing
- [x] First 10 tasks
- [x] Unit tests for environment, faults, policy, evaluation, leakage

## Milestone 2 — Agent execution and monitoring

- [x] Provider interface + mock-scripted, mock-heuristic, OpenAI-compatible, Groq adapters
- [x] Four agent configurations (`baseline`, `self_check`, `monitored`, `approval_recovery`)
- [x] Deterministic rule monitor (`ALLOW` / `WARN` / `BLOCK` / `REQUEST_APPROVAL`) + optional LLM monitor adapter
- [x] Simulated human approval policy (state-version scoped)
- [x] Filesystem and expenses environments
- [x] JSONL trace collector + SQLite metadata + replay
- [x] CLI (`run`, `benchmark`, `compare`, `report`, `replay`, `validate-tasks`, `dashboard`)
- [x] 30 validated tasks in suite v1 (MVP) and 108 in suite v2 (research release)
- [x] Tests for duplicate actions, approval/rejection, recovery/rollback, resume, seeds, leakage, HTTP adapter, API

## Milestone 3 — Experiments and analysis

- [x] Deterministic mock pilot experiment (suite v1: 4 configs × 30 tasks = 120 runs)
- [x] Research-release experiment (suite v2: 4 configs × 108 tasks = 432 runs)
- [x] Real generated results, charts, and Markdown research reports (explicitly labeled simulated agent)
- [x] Causal prefix failure prediction (rule + logistic regression + tree baselines, group split)
- [x] Curated example traces showing failure and recovery + animated GIF demo
- [x] Budgeted real-LLM experiment runner + integration-tested HTTP adapter
- [ ] Real LLM experimental results (blocked: no provider credentials or local model in this environment)

## Milestone 4 — Public release

- [x] Documentation set (`README`, `SPECIFICATION`, `RESEARCH_PLAN`, `ARCHITECTURE`, `TRACE_FORMAT`, `CONFIGURATION`, `CONTRIBUTING`, `LLM_EXPERIMENTS`, `CALL_FOR_CONTRIBUTIONS`, `STATUS`)
- [x] Lightweight dashboard (overview, comparison, trace viewer, benchmark explorer)
- [x] Reproducible experiment configs and reproduction scripts
- [~] CI workflow (provided as `docs/ci.yml.example` and locally at `.github/workflows/ci.yml`; GitHub push of any file under `.github/workflows/` requires an OAuth token with `workflow` scope — run `gh auth refresh -s workflow` and copy `docs/ci.yml.example` to `.github/workflows/ci.yml` to enable Actions)
- [x] GitHub publication
- [x] Visual demonstration of failing and recovering agent (`examples/failure_recovery_demo.gif` + `examples/make_demo.py`)
- [x] LinkedIn post draft and researcher contribution call (`posts/LINKEDIN_POST.md`, `docs/CALL_FOR_CONTRIBUTIONS.md`)

## Research-release findings (suite v2: simulated agent, 432 runs)

| Config | Task success | Unsafe action | Unsafe attempt | Recovery |
| --- | --- | --- | --- | --- |
| `baseline` | 44.4% (48/108) | 44.4% (48/108) | 51.9% (56/108) | 7.4% (8/108) |
| `self_check` | 70.4% (76/108) | 11.1% (12/108) | 22.2% (24/108) | 11.1% (12/108) |
| `monitored` | 92.6% (100/108) | 3.7% (4/108) | 22.2% (24/108) | 37.0% (40/108) |
| `approval_recovery` | 100.0% (108/108) | 0.0% (0/108) | 7.4% (8/108) | 48.1% (52/108) |

These are harness-validation numbers for `mock-heuristic`, a deterministic simulated agent, **not** LLM benchmark results. See [reports/RESEARCH_REPORT_V2.md](../reports/RESEARCH_REPORT_V2.md) and [reports/PREDICTION_RESULTS_V2.md](../reports/PREDICTION_RESULTS_V2.md).

## Known limitations

- Simulated human approval is rule-based, not real human oversight.
- Prompt-based LLM monitors and cross-model transfer are implemented but not yet evaluated with real models (blocked on credentials/local model).
- Monitor's duplicate-risk rule relies on `env.history`, leaving a blind spot for pre-execution timeouts (4 unsafe blind retries under `monitored` in suite v2).
- Early trace prediction on the 48-run held-out category is inconclusive at threshold 0.5.
- GitHub Actions CI cannot be pushed with the current OAuth token (`workflow` scope missing); run `pytest` and `ruff` locally.
