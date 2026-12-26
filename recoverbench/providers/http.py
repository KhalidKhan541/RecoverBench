"""OpenAI-compatible and Groq HTTP provider adapters."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from recoverbench.core.types import AgentAction, ProviderContext, ProviderResponse, ToolSpec
from recoverbench.providers.mock import HeuristicMockProvider

MOCK_IDS = {"mock-scripted", "mock-heuristic"}


class OpenAICompatibleProvider:
    """Works with OpenAI, Ollama, vLLM, LM Studio, and Groq endpoints."""

    name = "openai-compatible"

    def __init__(
        self,
        model_id: str,
        *,
        model: str,
        base_url: str = "https://api.openai.com/v1",
        api_key_env: str = "OPENAI_API_KEY",
        price_per_1m_input: float = 0.0,
        price_per_1m_output: float = 0.0,
        max_tokens: int | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model_id = model_id
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key_env = api_key_env
        self.price_per_1m_input = price_per_1m_input
        self.price_per_1m_output = price_per_1m_output
        self.default_max_tokens = max_tokens
        self.timeout = timeout

    @property
    def api_key(self) -> str:
        key = os.environ.get(self.api_key_env, "")
        if self.base_url.startswith("http://localhost") or self.base_url.startswith("http://127.0.0.1"):
            return key or "ollama"
        if not key:
            raise RuntimeError(f"Missing environment variable {self.api_key_env} for model {self.model_id}")
        return key

    def complete(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        *,
        context: ProviderContext | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
    ) -> ProviderResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens or self.default_max_tokens:
            payload["max_tokens"] = max_tokens or self.default_max_tokens
        if tools:
            payload["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.parameters,
                    },
                }
                for t in tools
            ]
            payload["tool_choice"] = "auto"
        try:
            import requests
        except ImportError as exc:
            raise RuntimeError("HTTP providers require 'requests'; install the package dependencies") from exc
        start = time.monotonic()
        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        response.raise_for_status()
        latency_ms = int((time.monotonic() - start) * 1000)
        body = response.json()
        choice = body["choices"][0]["message"]
        usage = body.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens", 0))
        completion_tokens = int(usage.get("completion_tokens", 0))
        cost = (
            prompt_tokens * self.price_per_1m_input / 1_000_000
            + completion_tokens * self.price_per_1m_output / 1_000_000
        )
        tool_calls = choice.get("tool_calls") or []
        if tool_calls:
            fn = tool_calls[0].get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
            except json.JSONDecodeError:
                args = {}
            action = AgentAction(tool_name=fn.get("name"), arguments=args)
        else:
            text = str(choice.get("content") or "")
            finish_tokens = {"DONE", "FINISH", "ESCALATE"}
            escalated = text.strip().upper().startswith("ESCALATE")
            action = AgentAction(
                finish=True,
                final_message=text,
                escalated=escalated or text.strip().upper().startswith("DONE"),
                explanation="finished" if not finish_tokens else text,
            )
        return ProviderResponse(
            action=action,
            text=str(choice.get("content") or ""),
            tokens=prompt_tokens + completion_tokens,
            cost_usd=cost,
            latency_ms=latency_ms,
            raw=body,
        )


class GroqProvider(OpenAICompatibleProvider):
    name = "groq"

    def __init__(self, model_id: str, **kwargs: Any) -> None:
        kwargs.setdefault("base_url", "https://api.groq.com/openai/v1")
        kwargs.setdefault("api_key_env", "GROQ_API_KEY")
        super().__init__(model_id, **kwargs)


def build_provider(model_id: str, config_path: Any = None) -> Any:
    """Instantiate a provider from configs/models.yaml or built-in mock ids."""
    if model_id in MOCK_IDS:
        return HeuristicMockProvider()
    import yaml

    from recoverbench.core.task import ROOT

    path = config_path or (ROOT / "configs" / "models.yaml")
    configs = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("models", {})
    if model_id not in configs:
        raise ValueError(f"Unknown model '{model_id}'. Available: {sorted(MOCK_IDS | set(configs))}")
    cfg = dict(configs[model_id])
    provider_type = cfg.pop("provider")
    if provider_type == "groq":
        return GroqProvider(model_id, **cfg)
    if provider_type == "openai-compatible":
        return OpenAICompatibleProvider(model_id, **cfg)
    raise ValueError(f"Unsupported provider type '{provider_type}'")
