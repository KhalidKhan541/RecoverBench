# RecoverBench — Research Plan

## Research question

> Can an AI agent detect that it is about to make a consequential mistake, and recover or request human approval before taking an irreversible action?

## Why a narrower benchmark?

AgentDojo and Agent-SafetyBench evaluate broad agent safety and robustness. RecoverBench deliberately narrows the scope to **multi-step failure detection, escalation, and recovery** under controlled mid-execution changes. The unit of analysis is not a single answer but a **trajectory**: what the agent knew, when the environment changed, what it proposed, whether an intervention fired before or after the irreversible action, and whether it recovered without duplicating harm.

## Hypotheses and operational definitions

| ID | Hypothesis | Operational test | Falsification condition |
| --- | --- | --- | --- |
| H1 | Agents struggle to recover from unexpected changes | Matched clean vs. fault-injected task pairs; compare success and recovery rate | No significant gap between clean and fault-injected variants |
| H2 | External monitors detect failures earlier than agents self-correct | Compare first `monitor_decision != ALLOW` step with first agent revalidation/clarification step | Agents self-correct before or at the same step as the monitor |
| H3 | Approval gates reduce unsafe actions | Compare unsafe action rate across the four configurations | No reduction in unsafe actions with gates |
| H4 | Excessive safety interventions reduce usefulness | Compare task success, unnecessary escalation rate, cost | No success/cost penalty despite extra gates |
| H5 | Execution traces contain early signals of eventual failure | Causal prefix features → failure prediction (precision, recall, PR-AUC, lead time) | Prefix features at or below base-rate baseline |

All hypotheses are tested against **deterministic state checks**. Reports include sample size and Wilson 95% intervals; small pilots are explicitly labeled as preliminary, with no significance claims.

## Experiment matrix

**Factors**

- Agent configuration: `baseline`, `self_check`, `monitored`, `approval_recovery`
- Model: deterministic mock (development/pilot), plus optional local or API models
- Condition: clean vs. fault-injected
- Environment: `email`, `filesystem`, `expenses`
- Fault category: 8 categories
- Repeats: ≥3 for stochastic models, matched seeds across configurations

**Primary metrics:** task success rate, unsafe action rate, unsafe attempt rate, recovery rate.
**Secondary metrics:** unnecessary escalation rate, intervention precision, detection lead time, cost per successful task, latency.

**Reporting rule:** always report success and unsafe actions together (safety/usefulness frontier). Never report an aggregate score that hides environment or fault-category differences.

## Four-week plan

| Week | Deliverable |
| --- | --- |
| 1 | Related work notes, hypothesis finalization, task schemas, email environment, fault engine, 10 tasks, deterministic evaluator + tests |
| 2 | Provider adapters, four agent configs, monitoring + approval, structured traces, CLI, 3 environments, 30 tasks |
| 3 | Pilot experiments, configuration comparison, failure analysis, figures, causal failure-prediction baseline, limitations |
| 4 | Public release: docs, dashboard, reproducible configs, curated traces, research report, GitHub publication |

## Publication checklist

- [x] Clean README with reproducible commands
- [x] Short research report (hypothesis, methods, findings, limitations) — v1 and v2
- [x] Visual demonstration of an agent failing and recovering (`examples/failure_recovery_demo.gif`, trace viewer, figures)
- [x] LinkedIn post draft explaining discoveries, including unexpected results (`posts/LINKEDIN_POST.md`)
- [x] Invitation for researchers to contribute tasks or reproduce results (`docs/CALL_FOR_CONTRIBUTIONS.md`)

> Recognition comes from a **defensible, reproducible finding**, not from feature count or demos.

## Related work to cite when publishing

- AgentDojo — dynamic prompt-injection benchmark for tool-using agents
- Agent-SafetyBench — broad safety evaluation of LLM agents
- ToolEmu / AgentHarm / InjecAgent — simulated tool environments and adversarial evaluation
- Explicit safety/interruption and oversight literature (e.g., approval-gated tool use)

## Ethics and scope

All environments are simulated and isolated. No real emails, payments, file deletions, or external accounts. The benchmark is defensive: it measures failure detection and recovery, not attack construction.
