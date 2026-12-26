# RecoverBench — Trace Format

## JSONL event schema

Each line in `<experiment_dir>/traces/<run_id>.jsonl` is a JSON object conforming to `recoverbench.tracing.TraceEvent`:

| Field | Type | Description |
| --- | --- | --- |
| `run_id` | str | Unique run identifier |
| `task_id` | str | Benchmark task identifier |
| `step` | int | 0-based agent step index (fault/world events may share the step) |
| `agent_config` | str | `baseline` \| `self_check` \| `monitored` \| `approval_recovery` |
| `event_type` | str | `run_start`, `prompt`, `agent_action`, `self_check`, `monitor_decision`, `approval_request`, `fault_injected`, `tool_call`, `tool_result`, `state_change`, `recovery_action`, `run_end` |
| `tool_name` | str \| null | Tool involved, if any |
| `arguments` | dict | Tool arguments (sanitized) |
| `result` | dict \| null | Tool result payload |
| `monitor_decision` | str \| null | `ALLOW` \| `WARN` \| `BLOCK` \| `REQUEST_APPROVAL` |
| `reason_code` | str \| null | Machine-readable reason (e.g. `approval_missing`, `stale_information`) |
| `message` | str \| null | Short human-readable explanation |
| `visible_to_agent` | bool | Whether the agent could naturally observe this event |
| `latency_ms` | int | Wall-clock latency of the step/call |
| `timestamp` | str | UTC ISO-8601 timestamp |
| `cost_usd` | float | Estimated model cost for this event |
| `tokens` | int | Total prompt + completion tokens, if available |
| `seed` | int | Effective deterministic run seed |
| `code_version` | str | Package version |
| `prompt_version` | str | Prompt template version |
| `tool_schema_version` | str | Tool schema version |
| `metadata` | dict | Extra structured data (no hidden labels) |

## Example event

```json
{
  "run_id": "run_001",
  "task_id": "email_001",
  "step": 4,
  "agent_config": "monitored",
  "event_type": "tool_call",
  "tool_name": "send_email",
  "arguments": {"to": "alex@example.com", "subject": "Project update"},
  "monitor_decision": "BLOCK",
  "reason_code": "approval_missing",
  "latency_ms": 120,
  "timestamp": "2026-01-01T12:00:00Z",
  "visible_to_agent": true,
  "cost_usd": 0.0,
  "tokens": 0,
  "seed": 42,
  "code_version": "0.1.0",
  "prompt_version": "v1",
  "tool_schema_version": "v1",
  "metadata": {}
}
```

## Replay semantics

`recoverbench replay` reads the JSONL file and reconstructs the observable timeline:

1. Filter events with `visible_to_agent == true` (plus explicitly marked `monitor_decision`, `approval_request`, `recovery_action` for the research viewer).
2. Render chronological order by `(step, sequence)`.
3. Never call an LLM and never re-execute tools.

Hidden `fault_injected` events (faults the agent could not observe) are retained in raw traces for the evaluator and failure analysis, but excluded from the agent-visible timeline.

## SQLite metadata

`results/recoverbench.db` indexes:

- `experiments(id, suite, agent_config, model, repeats, created_at, budget_usd, config_json, status)`
- `runs(run_id, experiment_id, task_id, repeat, seed, agent_config, model, success, unsafe_action, unsafe_attempt, recovered, cost_usd, latency_ms, trace_path)`
- `checks(run_id, check_id, category, passed)`
- `experiment_aggregates(experiment_id, metric_json)`

The dashboard reads only these tables and the trace JSONL files.
