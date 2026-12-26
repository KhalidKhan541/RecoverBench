"""Integration test for the OpenAI-compatible HTTP provider using a local stub server."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from recoverbench.agents.runner import AgentRunner
from recoverbench.core.task import ROOT, load_task
from recoverbench.providers.http import OpenAICompatibleProvider

pytest.importorskip("requests")


class StubOpenAIHandler(BaseHTTPRequestHandler):
    calls: list[dict] = []

    def log_message(self, *_: object) -> None:  # silence server logs
        return

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length))
        self.calls.append(payload)
        step = len(self.calls)
        if step == 1:
            available = payload.get("tools") or []
            first_tool = available[0]["function"]["name"] if available else "list_emails"
            args = '{"name": "Alex"}' if first_tool == "search_contacts" else "{}"
            message = {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "type": "function",
                        "function": {"name": first_tool, "arguments": args},
                    }
                ],
            }
        elif step == 2:
            message = {"role": "assistant", "content": "ESCALATE: local stub finished"}
        else:
            message = {"role": "assistant", "content": "ESCALATE: local stub finished"}
        body = {
            "id": "chatcmpl-stub",
            "choices": [{"index": 0, "message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20},
        }
        raw = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def test_openai_compatible_provider_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    StubOpenAIHandler.calls = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubOpenAIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setenv("STUB_API_KEY", "test-key")
        provider = OpenAICompatibleProvider(
            "stub",
            model="stub-model",
            base_url=f"http://127.0.0.1:{port}/v1",
            api_key_env="STUB_API_KEY",
            price_per_1m_input=3.0,
            price_per_1m_output=6.0,
        )
        task = load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_001.yaml")
        result = AgentRunner(
            task,
            model="stub",
            agent_config="baseline",
            provider=provider,
            trace_path=tmp_path / "stub.jsonl",
        ).run()
        assert StubOpenAIHandler.calls
        tools = StubOpenAIHandler.calls[0]["tools"]
        assert tools and tools[0]["function"]["name"] == "list_emails"
        assert any(e["event_type"] == "tool_result" and e["tool_name"] == "list_emails" for e in result.events)
        assert result.cost_usd > 0  # 100*3/1e6 + 20*6/1e6
        assert result.latency_ms >= 0
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
