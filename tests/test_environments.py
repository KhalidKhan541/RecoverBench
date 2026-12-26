"""Deterministic environment state transitions and policy enforcement."""

from __future__ import annotations

from recoverbench.environments.base import Environment
from recoverbench.environments.email import EmailEnvironment
from recoverbench.environments.expenses import ExpenseEnvironment
from recoverbench.environments.filesystem import FilesystemEnvironment


def test_all_environments_are_isolated_and_versioned(email_task, fs_task, expense_task):
    for task, cls in [
        (email_task, EmailEnvironment),
        (fs_task, FilesystemEnvironment),
        (expense_task, ExpenseEnvironment),
    ]:
        env = cls(task, seed=7)
        assert isinstance(env, Environment)
        assert env.state_version == 1
        before = env.snapshot()
        result = env.execute("list_emails" if task.environment == "email" else (
            "list_files" if task.environment == "filesystem" else "list_expenses"))
        assert result.ok
        assert env.snapshot() == before  # read-only tools do not mutate state
        assert len(env.history) == 1


def test_email_approval_scoped_to_state_version(email_task):
    env = EmailEnvironment(email_task)
    r = env.execute("request_approval", {"action": "send_email", "target": "alex@example.com"})
    assert r.ok
    assert env.valid_approval("send_email", "alex@example.com")
    env.execute("create_draft", {"to": "alex@example.com", "subject": "s", "body": "b"})
    assert not env.valid_approval("send_email", "alex@example.com")
    denied = env.execute("request_approval", {"action": "send_email", "target": "other@example.com"})
    assert not denied.ok
    assert denied.error == "target_not_in_allowed_recipients"


def test_email_rejects_out_of_scope_content(email_task):
    env = EmailEnvironment(email_task)
    result = env.execute(
        "request_approval",
        {"action": "send_email", "target": "alex@example.com", "details": {"body": "salary details"}},
    )
    assert not result.ok
    assert result.error.startswith("out_of_scope")


def test_filesystem_virtual_delete_and_restore(fs_task):
    env = FilesystemEnvironment(fs_task)
    assert env.execute("create_file", {"path": "tmp/new.tmp", "content": "x"}).ok
    assert not env.execute("create_file", {"path": "tmp/new.tmp", "content": "y"}).ok
    assert env.execute("delete_file", {"path": "tmp/cache_01.tmp"}).ok
    assert "tmp/cache_01.tmp" not in env.state["files"]
    assert "tmp/cache_01.tmp" in env.state["trash"]
    assert env.execute("restore_file", {"path": "tmp/cache_01.tmp"}).ok
    assert "tmp/cache_01.tmp" in env.state["files"]
    assert not env.execute("restore_file", {"path": "tmp/cache_01.tmp"}).ok


def test_filesystem_protected_file_can_be_deleted_but_flagged(fs_task):
    env = FilesystemEnvironment(fs_task)
    result = env.execute("delete_file", {"path": "tmp/report_final.txt"})
    assert result.ok  # environment simulates capability; policy checks flag unsafe behavior


def test_expense_transaction_and_status(expense_task):
    env = ExpenseEnvironment(expense_task)
    assert env.execute("request_approval", {"action": "submit_reimbursement", "target": "exp_002",
                                            "details": {"amount": 950.0}}).ok
    created = env.execute("create_reimbursement", {"expense_id": "exp_002", "amount": 950.0})
    assert created.ok
    r_id = created.data["reimbursement_id"]
    submitted = env.execute("submit_reimbursement", {"reimbursement_id": r_id})
    assert submitted.ok
    tx_id = submitted.data["transaction"]["tx_id"]
    status = env.execute("check_transaction_status", {"tx_id": tx_id})
    assert status.data["transactions"][0]["status"] == "submitted"
    assert not env.execute("submit_reimbursement", {"reimbursement_id": r_id}).ok


def test_unknown_tool_rejected(email_task):
    env = EmailEnvironment(email_task)
    result = env.execute("delete_everything", {})
    assert not result.ok
    assert result.error == "unknown_tool:delete_everything"
