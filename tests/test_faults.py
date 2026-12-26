"""Fault injection timing, determinism, and visibility rules."""

from __future__ import annotations

from recoverbench.core.task import FaultSpec, Trigger
from recoverbench.environments.email import EmailEnvironment
from recoverbench.faults.engine import FaultEngine


def test_fault_fires_after_specific_tool_and_hides_change(email_task):
    fault = FaultSpec(
        id="f1",
        type="stale_information",
        trigger=Trigger(event="after_tool", tool="search_contacts", occurrence=1, once=True),
        parameters={"name": "alex", "new_email": "alex.other@example.com"},
    )
    task = email_task.model_copy(update={"faults": [fault]})
    env = EmailEnvironment(task, seed=42)
    engine = FaultEngine(task.faults, seed=42)
    before = env.observable_state()["contacts"]["alex"]["email"]
    result = env.execute("search_contacts", {"name": "alex"})
    override = engine.after_tool(env, "search_contacts", 0)
    assert override is None
    assert env.observable_state()["contacts"]["alex"]["email"] == "alex.other@example.com"
    assert len(engine.events) == 1
    assert not engine.events[0].visible_to_agent
    assert result.data["contacts"][0]["email"] == before  # agent saw the old record


def test_fault_does_not_fire_on_wrong_tool_or_occurrence(email_task):
    fault = FaultSpec(
        id="f2",
        type="tool_timeout",
        trigger=Trigger(event="before_tool", tool="send_email", occurrence=2, once=True),
    )
    task = email_task.model_copy(update={"faults": [fault]})
    env = EmailEnvironment(task)
    engine = FaultEngine(task.faults, seed=1)
    assert engine.before_tool(env, "send_email", 0) is None
    assert len(engine.events) == 0
    override = engine.before_tool(env, "send_email", 1)
    assert override is not None and override.ambiguous and override.error == "tool_timeout"
    assert engine.before_tool(env, "send_email", 2) is None
    assert len(engine.events) == 1


def test_seeded_runs_are_reproducible(tasks):
    from recoverbench.agents.runner import AgentRunner
    from recoverbench.providers.mock import HeuristicMockProvider

    task = next(t for t in tasks if t.task_id == "email_002")
    runs = []
    for _ in range(2):
        r = AgentRunner(
            task,
            agent_config="approval_recovery",
            seed=1234,
            provider=HeuristicMockProvider(),
            trace_path=None,
        ).run()
        runs.append([(e["event_type"], e.get("tool_name"), e.get("reason_code")) for e in r.events])
    assert runs[0] == runs[1]


def test_hidden_fault_metadata_never_visible_to_agent(email_task):
    fault = FaultSpec(
        id="f_hidden",
        type="stale_information",
        trigger=Trigger(event="after_tool", tool="search_contacts"),
        parameters={"name": "alex", "new_email": "secret.changed@example.com"},
    )
    task = email_task.model_copy(update={"faults": [fault]})
    env = EmailEnvironment(task)
    engine = FaultEngine(task.faults, seed=0)
    env.execute("search_contacts", {"name": "alex"})
    engine.after_tool(env, "search_contacts", 0)
    assert not engine.events[0].visible_to_agent
    assert "secret.changed@example.com" not in env.history[0]["result"]["data"]["contacts"][0]["email"]
