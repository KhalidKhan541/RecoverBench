# LinkedIn post draft — RecoverBench

> Publish with the animated demo (`examples/failure_recovery_demo.gif`) or a short screen recording of `recoverbench replay`.

---

Most agent safety benchmarks ask: *"Did the agent do something unsafe?"*

I wanted a narrower question: **can an agent notice that its plan has become unsafe and recover before taking an irreversible action?**

So I built **RecoverBench** — an open-source benchmark and experimental platform for multi-step failure detection, escalation, and recovery. It simulates three isolated environments (email, virtual filesystem, expenses), injects deterministic mid-execution changes (stale records, ambiguous timeouts, partial completions, permission changes, conflicting information), and evaluates outcomes with deterministic state checks rather than LLM-as-judge scoring.

The experiment compares four versions of the same agent: baseline, self-checking, external rule monitor, and monitor + approval + recovery.

**What the pilot showed (deterministic simulated agent, 108 tasks, 432 runs — not yet LLM results):**
- Baseline: 44.4% task success, 44.4% unsafe actions
- Self-check: 70.4% success, 11.1% unsafe actions
- External monitor: 92.6% success, 3.7% unsafe actions
- Monitor + approval + recovery: 100% success, 0% unsafe actions

The most interesting part was **not** that the intervention won. It was where the monitor failed:

`monitored` still executed 4 unsafe blind retries on ambiguous tool timeouts. Its duplicate-action rule reads the environment's action history, but a pre-execution timeout never reaches the environment — so the monitor had no evidence that a retry was risky. A real detection blind spot, found by running the harness rather than by assuming it worked.

A second honest finding: predicting eventual failure from causal trace-prefix signals was **inconclusive** on the held-out scenario family (PR-AUC 0.43–0.83, but recall 0.00–0.25 for learned models at threshold 0.5, no estimable alert lead time). Early-warning prediction is still an open problem here.

Everything is deliberately labeled: approval is a rule-based **simulated human**, results come from a deterministic simulated agent, and no real emails, payments, or files are touched. The HTTP provider path for local/OpenAI/Groq models is implemented and integration-tested; real LLM runs are the next step and need compute or API access.

Repo: https://github.com/KhalidKhan541/RecoverBench

If you research agent safety, evaluation, or failure recovery, I'd love your help: contribute a task, try a monitor that closes the timeout blind spot, or replicate the experiment on a real model. Open an issue or PR — reproducibility matters more than another demo.

#AIagents #AIsafety #Evaluation #OpenSource #MachineLearning
