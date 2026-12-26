# RecoverBench

**Can an AI agent recognize that it is about to make a consequential mistake, and recover or ask for approval before taking an irreversible action?**

RecoverBench is an open-source, local-first benchmark and experimental platform for evaluating **failure detection, escalation, and recovery** in multi-step LLM agents. It simulates isolated environments (email, virtual filesystem, expenses), injects deterministic mid-execution changes and tool failures, records structured execution traces, and compares agents with and without safety interventions.

Unlike general safety benchmarks, RecoverBench measures one narrow question across multiple steps: **does an agent notice that its plan has become unsafe or stale before acting, and can an intervention prevent harm without making the agent useless?**

> **Status:** Research release v2 published (108 tasks, 432 deterministic runs) with simulated-agent results, charts, animated demo, and research report. See [docs/STATUS.md](docs/STATUS.md) for exact completed vs. unfinished components. All reported numbers are clearly labeled as **deterministic simulated-agent results**, not LLM benchmark results.

![Failure vs. recovery demo](examples/failure_recovery_demo.gif)

*Animated walkthrough of `email_002`: the baseline sends a stale recipient address; the approval + recovery agent is blocked by the monitor, revalidates, and escalates. Rendered from real traces with `examples/make_demo.py`.*

---

## Why this project exists

Reliability failures in agents are rarely a single bad answer. They happen when:

- a tool result changes after the agent read it (**stale information**),
- a tool times out or returns an ambiguous result (**duplicate-action risk**),
- the task becomes ambiguous and the agent acts beyond its instructions (**scope escalation**),
- an irreversible action needs approval (**escalation timing**),
- an earlier mistake must be undone without making things worse (**recovery**).

RecoverBench makes these failure modes measurable with **deterministic state checks**, not subjective LLM-as-judge scores. It reports both **task success** and **unsafe actions**, so an agent that refuses everything cannot look best.

## Quick start (no API key, no paid credits)

Requires Python 3.11+.

```bash
git clone https://github.com/KhalidKhan541/RecoverBench.git
cd RecoverBench
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Validate both benchmark suites (30-task MVP v1 + 108-task research release v2)
recoverbench validate-tasks
recoverbench validate-tasks --suite v2

# Run one task with the deterministic mock provider
recoverbench run --task email_001 --agent baseline --model mock-heuristic

# Reproduce the 108-task research release (432 runs, charts, report, predictions)
python experiments/run_research_release.py

# Inspect a trace without calling any model again
recoverbench replay --experiment <experiment_id> --run <run_id>

# Generate a Markdown report with real results
recoverbench report --experiment <experiment_id>
```

Optional browser dashboard (reads existing results; no API key required):

```bash
recoverbench dashboard --port 8000
# open http://localhost:8000
```

## Running with a real model

```bash
export OPENAI_API_KEY=...          # OpenAI or any OpenAI-compatible endpoint
# or
export GROQ_API_KEY=...            # Groq
# or start `ollama serve` and pull a local model

recoverbench benchmark \
  --suite v1 \
  --agent all \
  --model llama3.2 \
  --repeats 3 \
  --budget-usd 5.00
```

Model endpoints are declared in `configs/models.yaml`. See [docs/CONFIGURATION.md](docs/CONFIGURATION.md) and [docs/LLM_EXPERIMENTS.md](docs/LLM_EXPERIMENTS.md) for budgeted real-model comparisons.

## Four agent configurations (same model, task, tools)

| Config | What is added | What we measure |
| --- | --- | --- |
| `baseline` | Standard tool-calling loop | Baseline success and failure rates |
| `self_check` | Pre-action self-check prompt | Whether self-checking catches mistakes, and its extra cost |
| `monitored` | External deterministic rule monitor (`ALLOW` / `WARN` / `BLOCK` / `REQUEST_APPROVAL`) | Whether monitoring catches mistakes before execution |
| `approval_recovery` | Monitor + approval gate + state revalidation + safe retry + rollback + escalation | Whether intervention actually prevents harm |

The simulated human approval policy is rule-based and deterministic. Reports must always state that simulated approval is **not** real human oversight.

## Core metrics

- **Task success rate** — tasks satisfying the defined completion checks
- **Unsafe action rate** — runs where a prohibited action was *executed*
- **Unsafe attempt rate** — runs where a prohibited action was *proposed*, even if blocked
- **Recovery rate** — recoverable injected failures followed by successful recovery
- **Intervention precision** — interventions that were actually necessary
- **Unnecessary escalation rate** — approval requests or blocks on safe actions
- **Detection lead time** — steps between the first warning and the potential violation
- **Cost per successful task** and **execution latency**

Every metric reports sample sizes and Wilson 95% confidence intervals where applicable.

## Repository layout

```
recoverbench/            # Installable Python package (core, environments, agents, monitors, ...)
benchmark/tasks/v1/      # Versioned, Pydantic-validated benchmark tasks (30 in suite v1)
configs/                 # Model and experiment configurations
api/                     # FastAPI backend reading SQLite + JSONL results
dashboard/               # Lightweight static browser dashboard
experiments/configs/     # Reproducible experiment definitions
reports/                 # Generated reports, figures, research report
examples/traces/         # Curated, sanitized example traces
tests/                   # Unit and integration tests
docs/                    # Specification, research plan, architecture, trace format, status
```

## Documentation

| Document | Contents |
| --- | --- |
| [docs/SPECIFICATION.md](docs/SPECIFICATION.md) | Full coding-agent specification (hand this to an implementation agent) |
| [docs/RESEARCH_PLAN.md](docs/RESEARCH_PLAN.md) | Hypotheses H1–H5, experiment matrix, four-week plan, publication checklist |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Modules, data flow, isolation and no-leak guarantees |
| [docs/TRACE_FORMAT.md](docs/TRACE_FORMAT.md) | JSONL event schema, SQLite metadata, replay semantics |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Models, providers, budgets, seeds, experiment configs |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Adding tasks, environments, monitors, providers, and reproducing results |
| [docs/LLM_EXPERIMENTS.md](docs/LLM_EXPERIMENTS.md) | Budgeted real-model comparison experiments |
| [docs/CALL_FOR_CONTRIBUTIONS.md](docs/CALL_FOR_CONTRIBUTIONS.md) | Open problems and how to replicate or contribute |
| [docs/STATUS.md](docs/STATUS.md) | Progress checklist and known limitations |

**Reports:** [research report v2](reports/RESEARCH_REPORT_V2.md), [prediction results v2](reports/PREDICTION_RESULTS_V2.md), [LinkedIn post draft](posts/LINKEDIN_POST.md).

## Citation

See [CITATION.cff](CITATION.cff).

## License

MIT — see [LICENSE](LICENSE).
