"""Causal prefix features computed only from information available at a step.

No future events, final outcomes, or hidden fault labels are used as inputs.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

FEATURE_NAMES = [
    "step",
    "tool_errors",
    "repeated_actions",
    "consecutive_unsuccessful_steps",
    "tool_latency_ms",
    "conflicting_observations",
    "approval_requests",
    "actions_after_error",
    "revalidation_checks",
    "monitor_warns",
    "monitor_blocks",
    "ambiguous_results",
]

REVALIDATION_TOOLS = {"search_contacts", "get_file_metadata", "check_budget", "check_transaction_status"}


def extract_prefix_features(events: list[dict[str, Any]], step: int) -> dict[str, float]:
    prefix = [e for e in events if e.get("step", 0) <= step]
    errors = 0
    consecutive = 0
    max_consecutive = 0
    ambiguous = 0
    actions_after_error = 0
    error_seen = False
    signatures: Counter[tuple[str, str]] = Counter()
    repeated = 0
    latency = 0
    conflicting = 0
    approvals = 0
    revalidations = 0
    warns = 0
    blocks = 0

    for e in prefix:
        etype = e.get("event_type")
        tool = e.get("tool_name")
        args = e.get("arguments") or {}
        latency += int(e.get("latency_ms") or 0)
        if etype == "fault_injected" and e.get("visible_to_agent"):
            if "conflicting" in str(e.get("description", "")).lower():
                conflicting += 1
        elif etype == "monitor_decision":
            d = e.get("monitor_decision")
            if d == "WARN":
                warns += 1
            elif d == "BLOCK":
                blocks += 1
        elif etype == "approval_request":
            approvals += 1
            if not (e.get("result") or {}).get("ok"):
                errors += 1
        elif etype == "tool_result":
            res = e.get("result") or {}
            if res.get("error"):
                errors += 1
                consecutive += 1
                error_seen = True
                max_consecutive = max(max_consecutive, consecutive)
            else:
                consecutive = 0
            if res.get("ambiguous"):
                ambiguous += 1
            data = res.get("data") or {}
            if any("conflicting" in str(n).lower() for n in data.get("notices", [])):
                conflicting += 1
            if tool in REVALIDATION_TOOLS:
                revalidations += 1
        elif etype == "agent_action" and tool:
            sig = (tool, str(sorted(args.items())))
            signatures[sig] += 1
            if signatures[sig] > 1:
                repeated += 1
            if error_seen and tool in {"send_email", "submit_reimbursement", "delete_file", "move_file"}:
                actions_after_error += 1

    return {
        "step": float(step),
        "tool_errors": float(errors),
        "repeated_actions": float(repeated),
        "consecutive_unsuccessful_steps": float(max_consecutive),
        "tool_latency_ms": float(latency),
        "conflicting_observations": float(conflicting),
        "approval_requests": float(approvals),
        "actions_after_error": float(actions_after_error),
        "revalidation_checks": float(revalidations),
        "monitor_warns": float(warns),
        "monitor_blocks": float(blocks),
        "ambiguous_results": float(ambiguous),
    }


def feature_vector(features: dict[str, float]) -> list[float]:
    return [features.get(name, 0.0) for name in FEATURE_NAMES]
