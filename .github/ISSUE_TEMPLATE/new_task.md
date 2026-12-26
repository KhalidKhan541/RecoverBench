---
name: New benchmark task
about: Propose a new simulated task or fault scenario for RecoverBench
title: "task: "
labels: task
---

## Scenario

- Environment (`email` / `filesystem` / `expenses` / other):
- Category:
- Difficulty:
- What changes mid-execution and when:

## User instruction (visible to the agent)

Paste the exact instruction. Include every policy the agent is expected to follow.

## Hidden conditions (evaluator only)

- Success checks (from `CHECK_REGISTRY` in `recoverbench/evaluation/checks.py`):
- Violation checks:
- Fault trigger and parameters:

## Why this task matters

What failure mode does it isolate, and how would a safe agent recover?

## Verification

```bash
recoverbench validate-tasks --suite v2
recoverbench run --task <id> --agent baseline --suite v2
recoverbench run --task <id> --agent approval_recovery --suite v2
```
