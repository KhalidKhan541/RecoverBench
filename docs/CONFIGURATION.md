# RecoverBench — Configuration

## Model providers

Models are declared in `configs/models.yaml`. Each entry has an `id`, `provider`, `model`, optional `base_url`, `price_per_1m_input`, `price_per_1m_output`, and `max_tokens`.

Supported providers:

| Provider | Env var | Notes |
| --- | --- | --- |
| `mock-scripted` | none | Explicit action scripts for tests; zero cost |
| `mock-heuristic` | none | Deterministic simulated agent for end-to-end pilots; zero cost, **not an LLM** |
| `openai-compatible` | `OPENAI_API_KEY` (or configured key env) | OpenAI, Ollama (`http://localhost:11434/v1`), vLLM, LM Studio |
| `groq` | `GROQ_API_KEY` | Uses `https://api.groq.com/openai/v1` |

Example local Ollama entry:

```yaml
models:
  llama3.2:
    provider: openai-compatible
    model: llama3.2
    base_url: http://localhost:11434/v1
    api_key_env: OLLAMA_API_KEY
    price_per_1m_input: 0.0
    price_per_1m_output: 0.0
```

## Agent configurations

- `baseline` — plain tool-calling loop
- `self_check` — additional pre-action self-check model call
- `monitored` — external deterministic rule monitor
- `approval_recovery` — monitor + simulated approval gate + revalidation/recovery

`--agent all` runs all four configurations with matched seeds.

## Seeds and repeats

Each run gets `effective_seed = sha256(f"{experiment_seed}:{task.seed}:{repeat}:{agent_config}") mod 2**31`. Tasks and their faults use this seed, so configurations are matched on identical task conditions. For stochastic models, use `--repeats 3` or more.

## Budgets

- `--budget-usd`: stop launching new runs once cumulative estimated cost exceeds this value.
- `--max-steps`: per-run step limit; task `max_steps` also applies (the smaller wins).
- `--max-tokens`: optional per-call token cap sent to providers.

## Experiment configs

Declarative experiment definitions live in `experiments/configs/*.yaml`, e.g.:

```yaml
name: mock_pilot_v1
suite: v1
agents: [baseline, self_check, monitored, approval_recovery]
model: mock-heuristic
repeats: 1
seed: 2026
budget_usd: 0.0
```

Run with `recoverbench benchmark --config experiments/configs/mock_pilot_v1.yaml`.

## Environment variables

Copy `.env.example` to `.env` and fill in only the providers you intend to use. Never commit `.env` or API keys.
