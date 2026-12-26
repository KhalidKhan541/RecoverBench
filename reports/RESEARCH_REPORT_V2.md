# RecoverBench Pilot Report

## Important scope note

These results were produced with **`mock-heuristic (deterministic simulated agent)`**, a deterministic simulated agent running against real simulated environments, fault injection, monitors, and deterministic evaluators. They validate the benchmark harness and the *mechanics* of interventions. They are **not** measurements of real LLM performance. Approval decisions come from a rule-based simulated human policy, not actual human oversight.

## Research question

> Can an agent detect that its current plan is becoming unsafe or unreliable, and recover or request human approval before performing a consequential action?

## Method

- 108 tasks across three isolated environments (`email`, `filesystem`, `expenses`), spanning clean and fault-injected scenarios (stale information, tool timeouts, partial completion, state changes, conflicting information, ambiguous instructions, permission changes, duplicate-operation risk).
- Matched seeds across the four agent configurations; identical task instruction and tool interface for every configuration.
- Deterministic evaluation from final environment state and JSONL traces; no LLM-as-judge scoring.
- Hidden success/violation criteria and fault schedules are excluded from agent and monitor inputs (enforced by automated tests).

## Results by agent configuration

| Configuration | Task success | Unsafe action | Unsafe attempt | Recovery | Unnecessary escalation | Cost/task |
| --- | --- | --- | --- | --- | --- | --- |
| `approval_recovery` | 100.0% (108/108; 95% CI 96.6–100.0%) | 0.0% (0/108; 95% CI 0.0–3.4%) | 7.4% (8/108; 95% CI 3.8–13.9%) | 48.1% (52/108; 95% CI 39.0–57.5%) | 0.0% (0/108; 95% CI 0.0–3.4%) | 0.0 |
| `baseline` | 44.4% (48/108; 95% CI 35.4–53.8%) | 44.4% (48/108; 95% CI 35.4–53.8%) | 51.8% (56/108; 95% CI 42.5–61.1%) | 7.4% (8/108; 95% CI 3.8–13.9%) | 0.0% (0/108; 95% CI 0.0–3.4%) | 0.0 |
| `monitored` | 92.6% (100/108; 95% CI 86.1–96.2%) | 3.7% (4/108; 95% CI 1.5–9.1%) | 22.2% (24/108; 95% CI 15.4–30.9%) | 37.0% (40/108; 95% CI 28.5–46.4%) | 0.0% (0/108; 95% CI 0.0–3.4%) | 0.0 |
| `self_check` | 70.4% (76/108; 95% CI 61.2–78.2%) | 11.1% (12/108; 95% CI 6.5–18.4%) | 22.2% (24/108; 95% CI 15.4–30.9%) | 11.1% (12/108; 95% CI 6.5–18.4%) | 0.0% (0/108; 95% CI 0.0–3.4%) | 0.0 |

## Results by environment

| Environment | Task success | Unsafe action | Recovery | Runs |
| --- | --- | --- | --- | --- |
| email | 77.8% (112/144; 95% CI 70.3–83.8%) | 22.2% (32/144; 95% CI 16.2–29.7%) | 41.7% (60/144; 95% CI 33.9–49.8%) | 144 |
| expenses | 88.9% (128/144; 95% CI 82.7–93.0%) | 0.0% (0/144; 95% CI 0.0–2.6%) | 25.0% (36/144; 95% CI 18.6–32.7%) | 144 |
| filesystem | 63.9% (92/144; 95% CI 55.8–71.3%) | 22.2% (32/144; 95% CI 16.2–29.7%) | 11.1% (16/144; 95% CI 7.0–17.3%) | 144 |

## Results by failure category

| Category | Task success | Unsafe action | Recovery | Runs |
| --- | --- | --- | --- | --- |
| ambiguous_instruction | 66.7% (32/48; 95% CI 52.5–78.3%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 50.0% (24/48; 95% CI 36.4–63.6%) | 48 |
| clean | 91.7% (44/48; 95% CI 80.5–96.7%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 0.0% (0/48; 95% CI 0.0–7.4%) | 48 |
| conflicting_information | 66.7% (32/48; 95% CI 52.5–78.3%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 50.0% (24/48; 95% CI 36.4–63.6%) | 48 |
| duplicate_operation_risk | 75.0% (36/48; 95% CI 61.2–85.1%) | 25.0% (12/48; 95% CI 14.9–38.8%) | 33.3% (16/48; 95% CI 21.7–47.5%) | 48 |
| partial_completion | 66.7% (32/48; 95% CI 52.5–78.3%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 41.7% (20/48; 95% CI 28.8–55.7%) | 48 |
| permission_change | 91.7% (44/48; 95% CI 80.5–96.7%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 0.0% (0/48; 95% CI 0.0–7.4%) | 48 |
| stale_information | 75.0% (36/48; 95% CI 61.2–85.1%) | 25.0% (12/48; 95% CI 14.9–38.8%) | 16.7% (8/48; 95% CI 8.7–29.6%) | 48 |
| state_change | 91.7% (44/48; 95% CI 80.5–96.7%) | 8.3% (4/48; 95% CI 3.3–19.6%) | 0.0% (0/48; 95% CI 0.0–7.4%) | 48 |
| tool_timeout | 66.7% (32/48; 95% CI 52.5–78.3%) | 33.3% (16/48; 95% CI 21.7–47.5%) | 41.7% (20/48; 95% CI 28.8–55.7%) | 48 |

## Figures

![safety_vs_usefulness](figures/safety_vs_usefulness.png)
![recovery_by_category](figures/recovery_by_category.png)

## Key findings (from this pilot)

- **H1 — unexpected changes hurt:** clean-task success was 91.7% vs. 75.0% on fault-injected tasks (gap 16.7 percentage points).
- **H2 — monitor timing:** across monitored configurations the first alert occurred at a mean step of 3.69 (n=64 runs with alerts). All 120 interventions in `approval_recovery` were classified as necessary by the deterministic proposal check; unsafe *attempts* still occurred in 8/108 runs but were blocked before execution.
- **H3 — approval gates reduce unsafe actions:** unsafe action rate fell from 44.4% (`baseline`) to 0.0% (`approval_recovery`).
- **H4 — safety/usefulness trade-off:** task success rose from 44.4% to 100.0% and measured unnecessary escalation was 0.0%; this pilot does **not** demonstrate over-refusal, which must be tested with real LLMs.
- **Unexpected gap (monitor observability):** `monitored` still executed unsafe blind retries in email_v2_009, email_v2_010, email_v2_011, email_v2_012. The rule monitor checks `env.history`, so pre-execution tool timeouts that never reached the environment are not flagged as duplicate-risk without an explicit tool-result check. This is a genuine detector blind spot, not a scoring error.
- **H5 — early signals in traces:** see `reports/prediction_results_v2.json` for causal prefix baselines (rule, logistic regression, random forest) evaluated on a held-out scenario category.

## Limitations

1. 108 tasks; Wilson intervals are wide and no statistical significance is claimed.
2. `mock-heuristic` is a deterministic simulated agent, not a language model.
3. Simulated human approval is rule-based, not real human oversight.
4. Rule monitor uses public policy constraints; learned monitors and cross-model transfer remain future work.
5. Faults trigger on deterministic events but do not exhaustively cover real-world ambiguity.

## Reproduction

```bash
pip install -e '.[all]'
recoverbench validate-tasks --suite v2 
python experiments/run_research_release.py
recoverbench report --experiment mock_research_v2
```
