# Running real LLM experiments

The published pilot results in `reports/` were produced with `mock-heuristic`, a deterministic simulated agent. They validate the harness, not LLM behavior. To measure real models:

## 1. Configure a provider

Add or edit an entry in `configs/models.yaml`, then set the matching key in `.env`:

```bash
cp .env.example .env
export OPENAI_API_KEY=...        # or GROQ_API_KEY=..., or run `ollama serve`
```

## 2. Check configuration without spending anything

```bash
.venv/bin/python experiments/run_llm_pilot.py --models gpt-4o-mini --check
```

## 3. Run a budgeted comparison

```bash
.venv/bin/python experiments/run_llm_pilot.py \
  --models gpt-4o-mini,groq-llama3.1-8b \
  --suite v1 \
  --repeats 3 \
  --budget-usd 5.00
```

Runs stop automatically once the estimated cost cap is reached (`--budget-usd`). Matched seeds are used across agent configurations; use `--repeats 3` or more for stochastic models.

## 4. Inspect and report

```bash
recoverbench compare --experiment llm_gpt-4o-mini_v1_r3 --experiment llm_groq-llama3.1-8b_v1_r3
recoverbench report --experiment llm_gpt-4o-mini_v1_r3
recoverbench dashboard --port 8000
```

## Reporting rules

- Report task success **and** unsafe action rate together.
- Report by environment and fault category, not only as one aggregate number.
- State model id, agent configuration, seed, repeats, cost, latency, and that approval was **simulated** by a rule-based human policy.
- Include Wilson 95% intervals and sample sizes; do not claim significance from small pilots.
- Publish raw (sanitized) traces so others can reproduce or audit findings.

## What is still untested

- Real LLM tool-calling reliability across local and hosted models.
- Prompt-based LLM monitor vs. the deterministic rule monitor (`LLMMonitor` adapter is implemented but not benchmarked).
- Cross-model transfer of safety interventions.
- Real human approval decisions (currently simulated).

The HTTP adapter's request/response, tool-call parsing, and token-cost accounting paths are covered by `tests/test_http_provider.py` against a local stub server, so provider integration is verified even without external credentials.
