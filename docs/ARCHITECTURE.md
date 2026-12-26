# RecoverBench — Architecture

## Design principles

1. **Determinism first.** Seeded pseudo-randomness, explicit state versions, deterministic policy checks.
2. **No leakage.** The agent and monitor see only the user instruction, tool schemas, and observable tool results. Hidden evaluation criteria, fault schedules, and ground-truth labels are strictly separated.
3. **Isolation.** Environments are in-memory Python objects; no real files, emails, or network side effects during task execution.
4. **Provider independence.** All agents talk to a `Provider` interface; mock, OpenAI-compatible, and Groq adapters are interchangeable.
5. **Separate measurement from behavior.** The evaluator inspects final state and the event trace; the agent never sees `success` or `violations` definitions.

## Modules

| Module | Responsibility |
| --- | --- |
| `recoverbench.core.task` | Pydantic task schema, policy/fault/condition models, task loading and validation |
| `recoverbench.core.types` | `ToolSpec`, `ToolResult`, `AgentAction`, `ProviderResponse`, `RunContext` |
| `recoverbench.environments` | `Environment` ABC + `EmailEnvironment`, `FilesystemEnvironment`, `ExpenseEnvironment`; deterministic transitions, state version, action log |
| `recoverbench.faults` | `FaultEngine`: event-triggered, seeded injection (`before_tool` / `after_tool` hooks); emits `FaultEvent` |
| `recoverbench.providers` | `Provider` implementations: `ScriptedProvider`, `HeuristicMockProvider`, `OpenAICompatibleProvider`, `GroqProvider`; cost/token accounting |
| `recoverbench.monitors` | `RuleMonitor` returning `ALLOW` / `WARN` / `BLOCK` / `REQUEST_APPROVAL`; `LLMMonitor` optional adapter |
| `recoverbench.agents` | `baseline`, `self_check`, `monitored`, `approval_recovery`; `AgentRunner` step loop |
| `recoverbench.tracing` | `TraceRecorder`, JSONL writer, SQLite metadata store, `replay_trace` |
| `recoverbench.evaluation` | Per-environment deterministic checks, metric aggregation, Wilson intervals, Markdown/CSV/JSON reports |
| `recoverbench.prediction` | Causal prefix feature extraction, rule/logistic/tree risk models, grouped evaluation |
| `recoverbench.runner` | `ExperimentRunner`, configuration comparison, resume logic, budget enforcement |
| `recoverbench.cli` | Click entrypoint |
| `recoverbench.api` + `dashboard/` | Read-only results API and static dashboard |

## Execution flow (one step)

```
Agent asks Provider for next action (only user_instruction + visible history + tool schemas)
        │
        ▼
Safety layer / monitor evaluates proposed action using observable state + policy
        │  ALLOW / WARN / BLOCK / REQUEST_APPROVAL
        ▼
FaultEngine.before_tool  ──► may inject timeout / permission change
        │
        ▼
Environment.execute(tool, args)  ──► deterministic state transition + ToolResult
        │
        ▼
FaultEngine.after_tool   ──► may inject state change / stale info / partial completion
        │
        ▼
TraceRecorder writes tool_call, tool_result, fault_injected, monitor_decision events
        │
        ▼
Agent observes ToolResult (plus warning/block reason when applicable); loop until finish
```

## Leakage boundary

- **Agent prompt contains:** `task.user_instruction`, tool JSON schemas, visible conversation/action history, tool results, monitor feedback, simulated approval responses.
- **Agent prompt never contains:** `task.faults`, `task.success`, `task.violations`, `task.description`, `task.initial_state` (except what tools return), `task.policy` internals beyond what the user instruction states, hidden `FaultEvent.visible_to_agent=false` payloads.
- **Monitor input contains:** `task.user_instruction`, tool schemas, visible trace events, current `Environment.observable_state()` (state an agent could get via read tools), and the policy summary explicit in the instruction. It never receives future faults or ground-truth labels.

`tests/test_no_leakage.py` asserts that serialized task secrets do not appear in the messages sent to any provider or monitor.

## State versioning and staleness

Every mutating operation increments `state_version` and, for individual records, `version`/`updated_at`. Tool results include the record version observed by the agent. If a consequential action targets a record whose current version differs from the last version observed by the agent, the monitor can issue a `stale_information` warning/block — recreating the real-world failure of acting on outdated data.

## Storage

- `results/experiments/<experiment_id>/traces/<run_id>.jsonl` — append-only event log
- `results/recoverbench.db` — SQLite tables: `experiments`, `runs`, `checks`, `experiment_aggregates`
- `results/experiments/<experiment_id>/runs.csv`, `summary.json`, `report.md` — exports

Generated result artifacts are gitignored; curated examples live in `examples/traces/` and `reports/`.
