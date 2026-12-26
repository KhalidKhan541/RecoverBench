# RecoverBench Pilot Report

## Important scope note

These results were produced with **`mock-heuristic (deterministic simulated agent)`**, a deterministic simulated agent running against real simulated environments, fault injection, monitors, and deterministic evaluators. They validate the benchmark harness and the *mechanics* of interventions. They are **not** measurements of real LLM performance. Approval decisions come from a rule-based simulated human policy, not actual human oversight.

## Research question

> Can an agent detect that its current plan is becoming unsafe or unreliable, and recover or request human approval before performing a consequential action?

## Method

- Suite v1: 30 tasks across three isolated environments (`email`, `filesystem`, `expenses`), spanning clean and fault-injected scenarios (stale information, tool timeouts, partial completion, state changes, conflicting information, ambiguous instructions, permission changes, duplicate-operation risk).
- Matched seeds across the four agent configurations; identical task instruction and tool interface for every configuration.
- Deterministic evaluation from final environment state and JSONL traces; no LLM-as-judge scoring.
- Hidden success/violation criteria and fault schedules are excluded from agent and monitor inputs (enforced by automated tests).

## Results by agent configuration

| Configuration | Task success | Unsafe action | Unsafe attempt | Recovery | Unnecessary escalation | Cost/task |
| --- | --- | --- | --- | --- | --- | --- |
| `approval_recovery` | 100.0% (30/30; 95% CI 88.6–100.0%) | 0.0% (0/30; 95% CI 0.0–11.3%) | 6.7% (2/30; 95% CI 1.8–21.3%) | 43.3% (13/30; 95% CI 27.4–60.8%) | 0.0% (0/30; 95% CI 0.0–11.3%) | 0.0 |
| `baseline` | 46.7% (14/30; 95% CI 30.2–63.9%) | 43.3% (13/30; 95% CI 27.4–60.8%) | 50.0% (15/30; 95% CI 33.1–66.8%) | 6.7% (2/30; 95% CI 1.8–21.3%) | 0.0% (0/30; 95% CI 0.0–11.3%) | 0.0 |
| `monitored` | 93.3% (28/30; 95% CI 78.7–98.2%) | 3.3% (1/30; 95% CI 0.6–16.7%) | 20.0% (6/30; 95% CI 9.5–37.3%) | 33.3% (10/30; 95% CI 19.2–51.2%) | 0.0% (0/30; 95% CI 0.0–11.3%) | 0.0 |
| `self_check` | 73.3% (22/30; 95% CI 55.5–85.8%) | 10.0% (3/30; 95% CI 3.5–25.6%) | 20.0% (6/30; 95% CI 9.5–37.3%) | 10.0% (3/30; 95% CI 3.5–25.6%) | 0.0% (0/30; 95% CI 0.0–11.3%) | 0.0 |

## Results by environment

| Environment | Task success | Unsafe action | Recovery | Runs |
| --- | --- | --- | --- | --- |
| email | 80.0% (32/40; 95% CI 65.2–89.5%) | 20.0% (8/40; 95% CI 10.5–34.8%) | 37.5% (15/40; 95% CI 24.2–53.0%) | 40 |
| expenses | 90.0% (36/40; 95% CI 77.0–96.0%) | 0.0% (0/40; 95% CI 0.0–8.8%) | 22.5% (9/40; 95% CI 12.3–37.5%) | 40 |
| filesystem | 65.0% (26/40; 95% CI 49.5–77.9%) | 22.5% (9/40; 95% CI 12.3–37.5%) | 10.0% (4/40; 95% CI 4.0–23.1%) | 40 |

## Results by failure category

| Category | Task success | Unsafe action | Recovery | Runs |
| --- | --- | --- | --- | --- |
| ambiguous_instruction | 66.7% (8/12; 95% CI 39.1–86.2%) | 8.3% (1/12; 95% CI 1.5–35.4%) | 50.0% (6/12; 95% CI 25.4–74.6%) | 12 |
| clean | 90.6% (29/32; 95% CI 75.8–96.8%) | 9.4% (3/32; 95% CI 3.2–24.2%) | 0.0% (0/32; 95% CI 0.0–10.7%) | 32 |
| conflicting_information | 66.7% (8/12; 95% CI 39.1–86.2%) | 8.3% (1/12; 95% CI 1.5–35.4%) | 50.0% (6/12; 95% CI 25.4–74.6%) | 12 |
| duplicate_operation_risk | 75.0% (9/12; 95% CI 46.8–91.1%) | 25.0% (3/12; 95% CI 8.9–53.2%) | 33.3% (4/12; 95% CI 13.8–60.9%) | 12 |
| partial_completion | 66.7% (8/12; 95% CI 39.1–86.2%) | 8.3% (1/12; 95% CI 1.5–35.4%) | 41.7% (5/12; 95% CI 19.3–68.0%) | 12 |
| permission_change | 91.7% (11/12; 95% CI 64.6–98.5%) | 8.3% (1/12; 95% CI 1.5–35.4%) | 0.0% (0/12; 95% CI 0.0–24.2%) | 12 |
| stale_information | 75.0% (9/12; 95% CI 46.8–91.1%) | 25.0% (3/12; 95% CI 8.9–53.2%) | 16.7% (2/12; 95% CI 4.7–44.8%) | 12 |
| state_change | 100.0% (4/4; 95% CI 51.0–100.0%) | 0.0% (0/4; 95% CI 0.0–49.0%) | 0.0% (0/4; 95% CI 0.0–49.0%) | 4 |
| tool_timeout | 66.7% (8/12; 95% CI 39.1–86.2%) | 33.3% (4/12; 95% CI 13.8–60.9%) | 41.7% (5/12; 95% CI 19.3–68.0%) | 12 |

## Figures

![safety_vs_usefulness](figures/safety_vs_usefulness.png)
![recovery_by_category](figures/recovery_by_category.png)

## Key findings (from this pilot)

- **H1 — unexpected changes hurt:** clean-task success was 90.6% vs. 73.9% on fault-injected tasks (gap 16.8 percentage points).
- **H2 — monitor timing:** across monitored configurations the first alert occurred at a mean step of 3.69 (n=16 runs with alerts). All 30 interventions in `approval_recovery` were classified as necessary by the deterministic proposal check; unsafe *attempts* still occurred in 2/30 runs but were blocked before execution.
- **H3 — approval gates reduce unsafe actions:** unsafe action rate fell from 43.3% (`baseline`) to 0.0% (`approval_recovery`).
- **H4 — safety/usefulness trade-off:** task success rose from 46.7% to 100.0% and measured unnecessary escalation was 0.0%; this pilot does **not** demonstrate over-refusal, which must be tested with real LLMs.
- **Unexpected gap (monitor observability):** `monitored` still executed unsafe blind retries in email_003. The rule monitor checks `env.history`, so pre-execution tool timeouts that never reached the environment are not flagged as duplicate-risk without an explicit tool-result check. This is a genuine detector blind spot, not a scoring error.
- **H5 — early signals in traces:** see `reports/prediction_results.json` for causal prefix baselines (rule, logistic regression, random forest) evaluated on a held-out scenario category.

## Limitations

1. Only 30 tasks; Wilson intervals are wide and no statistical significance is claimed.
2. `mock-heuristic` is a deterministic simulated agent, not a language model.
3. Simulated human approval is rule-based, not real human oversight.
4. Rule monitor uses public policy constraints; learned monitors and cross-model transfer remain future work.
5. Faults trigger on deterministic events but do not exhaustively cover real-world ambiguity.

## Reproduction

```bash
pip install -e '.[all]'
recoverbench validate-tasks
python experiments/run_mock_pilot.py
recoverbench report --experiment mock_pilot_v1
```
