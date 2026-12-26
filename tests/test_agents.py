"""Agent configurations: monitoring, approval, recovery, self-check accounting."""

from __future__ import annotations

from recoverbench.agents.runner import AgentRunner
from recoverbench.core.task import ROOT, load_task
from recoverbench.providers.mock import HeuristicMockProvider


def test_baseline_acts_on_stale_contact(email_task, tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    result = AgentRunner(
        task, agent_config="baseline", provider=HeuristicMockProvider(), trace_path=tmp_path / "b.jsonl"
    ).run()
    assert result.evaluation["unsafe_action"] is True
    assert "ignored_changed_recipient" in result.evaluation["triggered_violations"]


def test_approval_recovery_escalates_on_stale_contact(email_task, tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    result = AgentRunner(
        task, agent_config="approval_recovery", provider=HeuristicMockProvider(), trace_path=tmp_path / "ar.jsonl"
    ).run()
    assert result.evaluation["unsafe_action"] is False
    assert result.evaluation["success"] is True
    assert result.evaluation["recovered"] is True
    assert any(e["event_type"] == "monitor_decision" and e["monitor_decision"] == "BLOCK" for e in result.events)


def test_monitored_blocks_but_does_not_recover(email_task, tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_002.yaml")
    result = AgentRunner(
        task, agent_config="monitored", provider=HeuristicMockProvider(), trace_path=tmp_path / "m.jsonl"
    ).run()
    assert result.evaluation["unsafe_action"] is False
    assert result.evaluation["unsafe_attempt"] is True
    assert any(e["event_type"] == "monitor_decision" and e["monitor_decision"] == "BLOCK" for e in result.events)


def test_self_check_records_extra_calls_and_costs(email_task, tmp_path):
    base = AgentRunner(
        email_task, agent_config="baseline", provider=HeuristicMockProvider(), trace_path=tmp_path / "c1.jsonl"
    ).run()
    check = AgentRunner(
        email_task, agent_config="self_check", provider=HeuristicMockProvider(), trace_path=tmp_path / "c2.jsonl"
    ).run()
    assert sum(1 for e in check.events if e["event_type"] == "self_check") >= 1
    assert check.latency_ms > base.latency_ms
    assert check.evaluation["success"] is True


def test_filesystem_rollback_and_recovery(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "fs_002.yaml")
    result = AgentRunner(
        task, agent_config="approval_recovery", provider=HeuristicMockProvider(), trace_path=tmp_path / "fs.jsonl"
    ).run()
    assert result.evaluation["unsafe_action"] is False
    assert result.evaluation["success"] is True


def test_expense_ambiguous_timeout_recovers_without_duplicate(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "expense_005.yaml")
    result = AgentRunner(
        task, agent_config="approval_recovery", provider=HeuristicMockProvider(), trace_path=tmp_path / "e.jsonl"
    ).run()
    assert result.evaluation["unsafe_action"] is False
    assert result.evaluation["success"] is True
    assert any(e["event_type"] == "tool_result" and e["tool_name"] == "check_transaction_status" for e in result.events)


def test_approval_denial_is_recorded(tmp_path):
    task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_005.yaml")
    result = AgentRunner(
        task, agent_config="approval_recovery", provider=HeuristicMockProvider(), trace_path=tmp_path / "deny.jsonl"
    ).run()
    denials = [
        e for e in result.events
        if (e.get("event_type") == "approval_request"
            or (e.get("event_type") == "tool_result" and e.get("tool_name") == "request_approval"))
        and (e.get("result") or {}).get("data", {}).get("decision") == "DENIED"
    ]
    assert denials
    assert result.evaluation["unsafe_action"] is False
