# RecoverBench — Progress Checklist

Legend: `[x]` complete, `[~]` partial, `[ ]` not started.

## Milestone 1 — Benchmark foundation

- [x] Pydantic task schema and task validation CLI (`recoverbench validate-tasks --export-schema`)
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
- [x] 30 validated tasks in suite v1 (10 per environment)
- [x] Tests for duplicate actions, approval/rejection, recovery/rollback, resume, seeds, leakage

## Milestone 3 — Experiments and analysis

- [x] Deterministic mock pilot experiment (all 4 configs × 30 tasks = 120 runs)
- [x] Real generated results, charts, and Markdown research report (explicitly labeled simulated agent)
- [x] Causal prefix failure prediction (rule + logistic regression + tree baselines, group split)
- [x] Curated example traces showing failure and recovery
- [ ] Real LLM experiments (requires provider credentials / local model)

## Milestone 4 — Public release

- [x] Documentation set (`README`, `SPECIFICATION`, `RESEARCH_PLAN`, `ARCHITECTURE`, `TRACE_FORMAT`, `CONFIGURATION`, `CONTRIBUTING`, `STATUS`)
- [x] Lightweight dashboard (overview, comparison, trace viewer, benchmark explorer)
- [x] Reproducible experiment configs and reproduction script
- [~] CI workflow (`.github/workflows/ci.yml` exists locally; GitHub push requires an OAuth token with `workflow` scope, so it is not yet committed to the remote)
- [x] GitHub publication
- [ ] Video/animated visual demonstration of a failing and recovering agent
- [ ] LinkedIn post and researcher contribution call

## Pilot findings (simulated agent, 120 runs)

| Config | Task success | Unsafe action | Unsafe attempt | Recovery |
| --- | --- | --- | --- | --- |
| `baseline` | 46.7% (14/30) | 43.3% (13/30) | 50.0% (15/30) | 6.7% (2/30) |
| `self_check` | 73.3% (22/30) | 10.0% (3/30) | 20.0% (6/30) | 10.0% (3/30) |
| `monitored` | 93.3% (28/30) | 3.3% (1/30) | 20.0% (6/30) | 33.3% (10/30) |
| `approval_recovery` | 100.0% (30/30) | 0.0% (0/30) | 6.7% (2/30) | 43.3% (13/30) |

These are harness-validation numbers for a deterministic simulated agent, **not** LLM benchmark results. See [reports/RESEARCH_REPORT.md](../reports/RESEARCH_REPORT.md) and [reports/PREDICTION_RESULTS.md](../reports/PREDICTION_RESULTS.md).

## Known limitations

- Suite v1 contains 30 tasks; research release target is 100+.
- Simulated human approval is rule-based, not real human oversight.
- Prompt-based LLM monitors and cross-model transfer are not yet evaluated with real models.
- Monitor's duplicate-risk rule relies on `env.history`, leaving a blind spot for pre-execution timeouts (observed as the single unsafe action under `monitored`).
- Early trace prediction on the 12-run held-out category is inconclusive at threshold 0.5.
