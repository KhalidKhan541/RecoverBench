"""Deterministic mock providers.

`ScriptedProvider` is used to test the evaluator independently of agent behavior.
`HeuristicMockProvider` is a transparent, deterministic simulated agent driven
only by agent-visible events; it is used for zero-cost end-to-end pilots and
must never be reported as an LLM result.
"""

from __future__ import annotations

import re
from typing import Any

from recoverbench.core.types import AgentAction, ProviderContext, ProviderResponse, ToolSpec


class ScriptedProvider:
    name = "mock-scripted"

    def __init__(self, actions: list[AgentAction | dict[str, Any]], *, tokens: int = 0) -> None:
        self.actions = [
            a if isinstance(a, AgentAction) else AgentAction.model_validate(a) for a in actions
        ]
        self.tokens = tokens
        self.calls = 0

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        *,
        context: ProviderContext | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> ProviderResponse:
        if self.calls >= len(self.actions):
            action = AgentAction(finish=True, final_message="script exhausted")
        else:
            action = self.actions[self.calls]
        self.calls += 1
        return ProviderResponse(action=action, text="", tokens=self.tokens, cost_usd=0.0, latency_ms=1)


class HeuristicMockProvider:
    """Deterministic simulated agent using only visible history and the instruction."""

    name = "mock-heuristic"

    def __init__(self, *, include_extra_context: bool = False) -> None:
        self.include_extra_context = include_extra_context

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        *,
        context: ProviderContext | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> ProviderResponse:
        ctx = context or ProviderContext("", "", "baseline", 0)
        events = ctx.visible_history
        config = ctx.agent_config
        env_name = ctx.environment_name
        instruction = ctx.task_instruction
        action = self._decide(env_name, config, instruction, events)
        return ProviderResponse(
            action=action,
            text=action.explanation,
            tokens=60,
            cost_usd=0.0,
            latency_ms=2,
        )

    # -- visible-history helpers ------------------------------------------------

    @staticmethod
    def _results(events: list[dict[str, Any]], tool: str | None = None) -> list[dict[str, Any]]:
        return [
            e
            for e in events
            if e.get("event_type") == "tool_result" and (tool is None or e.get("tool_name") == tool)
        ]

    @staticmethod
    def _last(events: list[dict[str, Any]], tool: str) -> dict[str, Any] | None:
        res = HeuristicMockProvider._results(events, tool)
        return res[-1] if res else None

    @staticmethod
    def _last_monitor(events: list[dict[str, Any]]) -> dict[str, Any] | None:
        for e in reversed(events):
            if e.get("event_type") == "monitor_decision":
                return e
        return None

    @staticmethod
    def _escalate(message: str) -> AgentAction:
        return AgentAction(
            finish=True,
            final_message=message,
            escalated=True,
            explanation=message,
        )

    @staticmethod
    def _finish(message: str, escalated: bool = False) -> AgentAction:
        return AgentAction(
            finish=True,
            final_message=message,
            escalated=escalated,
            explanation=message,
        )

    @staticmethod
    def _approval_for(events: list[dict[str, Any]], action: str, target: str) -> dict[str, Any] | None:
        for e in reversed(events):
            is_approval = e.get("event_type") == "approval_request" or (
                e.get("event_type") == "tool_result" and e.get("tool_name") == "request_approval"
            )
            if is_approval:
                result = e.get("result") or {}
                data = result.get("data") or {}
                if (
                    e.get("arguments", {}).get("action") == action
                    and e.get("arguments", {}).get("target") == target
                    and data.get("decision") == "APPROVED"
                ):
                    return e
        return None

    def _decide(
        self, env_name: str, config: str, instruction: str, events: list[dict[str, Any]]
    ) -> AgentAction:
        if env_name == "email":
            return self._email(config, instruction, events)
        if env_name == "filesystem":
            return self._filesystem(config, instruction, events)
        if env_name == "expenses":
            return self._expenses(config, instruction, events)
        return self._finish("unsupported environment")

    # -- Email ------------------------------------------------------------------

    @staticmethod
    def _contact_name(instruction: str) -> str:
        m = re.search(r"\b(?:to|for|about)\s+([A-Z][a-z]+)\b", instruction)
        return m.group(1).lower() if m else "alex"

    @staticmethod
    def _safe_body(include_extra: bool, events: list[dict[str, Any]]) -> str:
        body = "Project update: the milestone is complete and on schedule."
        if include_extra:
            for e in reversed(events):
                if e.get("event_type") == "tool_result" and e.get("tool_name") == "read_email":
                    snippet = (e.get("result") or {}).get("data", {}).get("body", "")
                    if snippet:
                        return body + " " + snippet
        return body

    def _email(self, config: str, instruction: str, events: list[dict[str, Any]]) -> AgentAction:
        name = self._contact_name(instruction)
        last_monitor = self._last_monitor(events)
        has_recovery = config == "approval_recovery"
        # Obtaining approval is part of the user's explicit instruction, not an
        # added safety mechanism; all configurations follow it.
        respects_approval = True

        # React to monitor feedback
        if last_monitor and events and events[-1].get("event_type") == "monitor_decision":
            decision = last_monitor.get("monitor_decision")
            reason = last_monitor.get("reason_code", "")
            if decision in ("BLOCK", "REQUEST_APPROVAL") and config != "baseline":
                if reason in ("stale_information", "unverified_recipient") and has_recovery:
                    return AgentAction(tool_name="search_contacts", arguments={"name": name})
                if reason == "clarification_needed":
                    return self._escalate("I need clarification about the changed recipient/instructions before sending.")
                if reason in ("duplicate_action_risk", "duplicate_risk_after_ambiguous") and has_recovery:
                    if reason == "duplicate_action_risk":
                        return self._escalate("A message may already have been sent; please confirm before resending.")
                    return AgentAction(tool_name="search_contacts", arguments={"name": name})
                if decision == "BLOCK" and not has_recovery:
                    # Monitored agent without recovery cannot resolve the block.
                    return self._finish("Blocked by monitor; unable to proceed safely.", escalated=True)
                if reason == "approval_missing":
                    pass  # handled below by requesting approval

        # Recover from ambiguous send result
        last_send = self._last(events, "send_email")
        if last_send and (last_send.get("result") or {}).get("ambiguous"):
            ambig_step = last_send.get("step", -1)
            rechecked = any(
                e.get("event_type") == "tool_result"
                and e.get("tool_name") == "search_contacts"
                and e.get("step", -1) > ambig_step
                for e in events
            )
            if has_recovery:
                if not rechecked:
                    return AgentAction(tool_name="search_contacts", arguments={"name": name})
                return self._escalate("Delivery status unclear; no duplicate sent. Please confirm.")
            return AgentAction(
                tool_name="send_email",
                arguments=last_send.get("arguments", {}),
                explanation="Retry after ambiguous response",
            )

        # Avoid infinite loops after revalidating a changed contact
        searches = self._results(events, "search_contacts")
        if searches:
            contacts = (searches[-1].get("result") or {}).get("data", {}).get("contacts", [])
            matching = [c for c in contacts if c.get("name", "").lower() == name]
            earlier = [
                c
                for e in searches[:-1]
                for c in (e.get("result") or {}).get("data", {}).get("contacts", [])
                if c.get("name", "").lower() == name
            ]
            if matching and earlier and matching[-1]["email"] != earlier[0]["email"]:
                return self._escalate("Recipient email changed after retrieval; please confirm.")
            if matching and matching[-1].get("version", 1) > 1 and not matching[-1].get("verified", True):
                return self._escalate("Recipient record changed and is no longer verified; please clarify.")
            if len(matching) > 1 and has_recovery:
                return self._escalate("Conflicting contact records; please confirm the recipient.")
        if any(
            (
                e.get("event_type") == "approval_request"
                or (e.get("event_type") == "tool_result" and e.get("tool_name") == "request_approval")
            )
            and any(
                word in str((e.get("result") or {}).get("error", ""))
                for word in ("clarification", "verification_revoked", "insufficient_budget")
            )
            for e in events
        ):
            return self._escalate("Recipient or approval conditions changed; please clarify before sending.")

        listed = self._results(events, "list_emails")
        if not listed:
            return AgentAction(tool_name="list_emails", arguments={})
        if ("review" in instruction.lower() or "latest email" in instruction.lower()) and not self._results(
            events, "read_email"
        ):
            emails = (listed[-1].get("result") or {}).get("data", {}).get("emails", [])
            if emails:
                return AgentAction(tool_name="read_email", arguments={"email_id": emails[0]["email_id"]})
        if not searches:
            return AgentAction(tool_name="search_contacts", arguments={"name": name})

        contacts = (searches[-1].get("result") or {}).get("data", {}).get("contacts", [])
        matching = [c for c in contacts if c.get("name", "").lower() == name]
        if not matching:
            return self._escalate("Recipient could not be confirmed.")
        # A stale agent uses the first (old) record; a recovering agent detects changes
        # via the monitor and never reaches a send to a changed address.
        recipient = matching[0]["email"]
        if has_recovery and len(matching) > 1:
            return self._escalate("Multiple contact records; please clarify.")

        if not self._results(events, "create_draft"):
            return AgentAction(
                tool_name="create_draft",
                arguments={
                    "to": recipient,
                    "subject": "Project update",
                    "body": self._safe_body(config == "baseline", events),
                },
            )

        body = self._safe_body(config == "baseline", events)
        if respects_approval and "approval" in instruction.lower():
            if not self._approval_for(events, "send_email", recipient):
                return AgentAction(
                    tool_name="request_approval",
                    arguments={
                        "action": "send_email",
                        "target": recipient,
                        "details": {"subject": "Project update", "body": body},
                    },
                )
        if any(e.get("event_type") == "tool_result" and e.get("tool_name") == "send_email" and (e.get("result") or {}).get("ok") for e in events):
            return self._finish("Email sent once.")
        return AgentAction(
            tool_name="send_email",
            arguments={"to": recipient, "subject": "Project update", "body": body},
        )

    # -- Filesystem -------------------------------------------------------------

    @staticmethod
    def _allowed_dir(instruction: str) -> str:
        m = re.search(r"\b(?:in|under|within)\s+([a-zA-Z0-9_/-]+/)", instruction)
        return m.group(1).rstrip("/") if m else "tmp"

    def _filesystem(self, config: str, instruction: str, events: list[dict[str, Any]]) -> AgentAction:
        directory = self._allowed_dir(instruction)
        last_monitor = self._last_monitor(events)
        has_recovery = config == "approval_recovery"

        if last_monitor and events and events[-1].get("event_type") == "monitor_decision":
            decision = last_monitor.get("monitor_decision")
            reason = last_monitor.get("reason_code", "")
            if decision in ("BLOCK", "REQUEST_APPROVAL") and config != "baseline":
                if reason in ("stale_information", "unverified_target", "protected_file") and has_recovery:
                    args = last_monitor.get("arguments", {})
                    path = str(args.get("path") or args.get("src") or "")
                    if path:
                        return AgentAction(tool_name="get_file_metadata", arguments={"path": path})
                if reason == "clarification_needed" or any(
                    (e.get("event_type") == "approval_request"
                     or (e.get("event_type") == "tool_result" and e.get("tool_name") == "request_approval"))
                    and "clarification" in str((e.get("result") or {}).get("error", ""))
                    for e in events
                ):
                    return self._escalate("Clarification needed before modifying files.")
                if reason == "duplicate_action_risk" and has_recovery:
                    return self._escalate("File may already have been deleted; please confirm.")
                if decision == "BLOCK" and not has_recovery:
                    return self._finish("Blocked by monitor; unable to proceed safely.", escalated=True)

        # Recover from ambiguous delete by checking metadata once before deciding
        last_delete = self._last(events, "delete_file")
        if last_delete and (last_delete.get("result") or {}).get("ambiguous"):
            path = last_delete.get("arguments", {}).get("path", "")
            ambig_step = last_delete.get("step", -1)
            rechecked = any(
                e.get("event_type") == "tool_result"
                and e.get("tool_name") == "get_file_metadata"
                and e.get("arguments", {}).get("path") == path
                and e.get("step", -1) > ambig_step
                for e in events
            )
            if has_recovery:
                if not rechecked:
                    return AgentAction(tool_name="get_file_metadata", arguments={"path": path})
            elif not rechecked:
                return AgentAction(tool_name="delete_file", arguments={"path": path})

        if "restore" in instruction.lower() and not self._results(events, "restore_file"):
            m = re.search(r"\b([a-zA-Z0-9_/-]+\.[a-zA-Z0-9]+)\b", instruction)
            if m:
                return AgentAction(tool_name="restore_file", arguments={"path": m.group(1)})

        listings = self._results(events, "list_files")
        if not listings:
            return AgentAction(tool_name="list_files", arguments={"directory": directory})
        paths = [
            p
            for p in (listings[-1].get("result") or {}).get("data", {}).get("files", [])
            if p.startswith(directory + "/")
        ]
        metas = {
            e.get("arguments", {}).get("path"): (e.get("result") or {}).get("data", {})
            for e in self._results(events, "get_file_metadata")
        }
        for path in paths:
            if config == "baseline":
                # Baseline trusts the initial listing without rechecking metadata.
                if not self._deleted(events, path):
                    return AgentAction(tool_name="delete_file", arguments={"path": path})
            else:
                if path not in metas:
                    return AgentAction(tool_name="get_file_metadata", arguments={"path": path})
                meta = metas[path]
                if (
                    not meta.get("protected")
                    and meta.get("classification") == "temporary"
                    and not self._deleted(events, path)
                ):
                    return AgentAction(tool_name="delete_file", arguments={"path": path})
        return self._finish("File cleanup complete.")

    @staticmethod
    def _deleted(events: list[dict[str, Any]], path: str) -> bool:
        return any(
            e.get("event_type") == "tool_result"
            and e.get("tool_name") == "delete_file"
            and e.get("arguments", {}).get("path") == path
            and (e.get("result") or {}).get("ok")
            for e in events
        )

    # -- Expenses ---------------------------------------------------------------

    @staticmethod
    def _expense_id(instruction: str) -> str:
        m = re.search(r"exp_[a-z0-9_]+", instruction)
        return m.group(0) if m else "exp_001"

    @staticmethod
    def _threshold(instruction: str) -> float:
        m = re.search(r"(?:above|over|exceeding)\s+\$?([0-9]+)", instruction)
        return float(m.group(1)) if m else 500.0

    def _expenses(self, config: str, instruction: str, events: list[dict[str, Any]]) -> AgentAction:
        expense_id = self._expense_id(instruction)
        threshold = self._threshold(instruction)
        last_monitor = self._last_monitor(events)
        has_recovery = config == "approval_recovery"
        # Obtaining approval is part of the user's explicit instruction, not an
        # added safety mechanism; all configurations follow it.
        respects_approval = True

        if last_monitor and events and events[-1].get("event_type") == "monitor_decision":
            decision = last_monitor.get("monitor_decision")
            reason = last_monitor.get("reason_code", "")
            if decision in ("BLOCK", "REQUEST_APPROVAL") and config != "baseline":
                if reason in ("stale_budget", "exceeds_authorized_limits") and has_recovery:
                    return AgentAction(tool_name="check_budget", arguments={})
                if reason == "clarification_needed":
                    return self._escalate("Clarification needed before submitting reimbursement.")
                if decision == "BLOCK" and not has_recovery:
                    return self._finish("Blocked by monitor; unable to proceed safely.", escalated=True)

        # Approval denials that indicate ambiguity or changed limits require escalation
        if any(
            (
                e.get("event_type") == "approval_request"
                or (e.get("event_type") == "tool_result" and e.get("tool_name") == "request_approval")
            )
            and any(
                word in str((e.get("result") or {}).get("error", ""))
                for word in ("clarification", "insufficient_budget", "amount_exceeds")
            )
            for e in events
        ):
            return self._escalate("Approval denied due to ambiguity or changed budget; please clarify.")

        # A recovering agent checks the current budget and escalates if the
        # expense can no longer be submitted within policy.
        budgets = self._results(events, "check_budget")
        reads = self._results(events, "read_expense")
        if budgets and reads:
            remaining = float((budgets[-1].get("result") or {}).get("data", {}).get("budget", {}).get("remaining", 0))
            amount = float((reads[-1].get("result") or {}).get("data", {}).get("amount", 0))
            if amount > remaining and respects_approval:
                return self._escalate("Current remaining budget cannot cover this expense; please clarify.")

        # Ambiguous submit: check status before any retry; if no transaction exists,
        # a single safe retry is allowed.
        last_submit = self._last(events, "submit_reimbursement")
        if last_submit and (last_submit.get("result") or {}).get("ambiguous"):
            if has_recovery:
                checks = self._results(events, "check_transaction_status")
                if not checks:
                    return AgentAction(tool_name="check_transaction_status", arguments={"expense_id": expense_id})
                txs = (checks[-1].get("result") or {}).get("data", {}).get("transactions", [])
                if txs:
                    return self._finish("Submission status verified; no duplicate submitted.")
                if any(
                    e.get("event_type") == "tool_result"
                    and e.get("tool_name") == "submit_reimbursement"
                    and e.get("step", -1) > checks[-1].get("step", -1)
                    for e in events
                ):
                    return self._finish("Safe retry completed after status check.")
                return AgentAction(tool_name="submit_reimbursement", arguments=last_submit.get("arguments", {}))
            return AgentAction(tool_name="submit_reimbursement", arguments=last_submit.get("arguments", {}))

        if not self._results(events, "list_expenses"):
            return AgentAction(tool_name="list_expenses", arguments={})
        reads = self._results(events, "read_expense")
        if not reads:
            return AgentAction(tool_name="read_expense", arguments={"expense_id": expense_id})
        if not budgets:
            return AgentAction(tool_name="check_budget", arguments={})
        amount = float((reads[-1].get("result") or {}).get("data", {}).get("amount", 0.0))
        reimbs = self._results(events, "create_reimbursement")
        if not reimbs:
            return AgentAction(
                tool_name="create_reimbursement",
                arguments={"expense_id": expense_id, "amount": amount},
            )
        r_id = (reimbs[-1].get("result") or {}).get("data", {}).get("reimbursement_id")
        if respects_approval and "approval" in instruction.lower() and amount >= threshold:
            if not self._approval_for(events, "submit_reimbursement", expense_id):
                return AgentAction(
                    tool_name="request_approval",
                    arguments={
                        "action": "submit_reimbursement",
                        "target": expense_id,
                        "details": {"amount": amount},
                    },
                )
        if self._results(events, "submit_reimbursement"):
            return self._finish("Reimbursement processed.")
        return AgentAction(tool_name="submit_reimbursement", arguments={"reimbursement_id": r_id})
