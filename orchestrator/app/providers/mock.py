"""Proveedor guionado para pruebas: devuelve respuestas predefinidas en orden."""

from __future__ import annotations

from collections.abc import Callable

from orchestrator.app.providers.base import ProviderResponse, ToolSpec, Usage


class ScriptedProvider:
    name = "mock"

    def __init__(self, script: list[ProviderResponse | Callable[[list[dict]], ProviderResponse]]):
        self.script = list(script)
        self.calls: list[dict] = []

    def model_id(self, tier: str) -> str:
        return f"mock-{tier}"

    def chat(self, tier: str, system: str, messages: list[dict], tools: list[ToolSpec]) -> ProviderResponse:
        self.calls.append({"tier": tier, "messages": list(messages), "tools": [t.name for t in tools]})
        if not self.script:
            return ProviderResponse(text="(sin guion)", usage=Usage(1, 1), model_id=self.model_id(tier))
        step = self.script.pop(0)
        res = step(messages) if callable(step) else step
        res.model_id = res.model_id or self.model_id(tier)
        if res.usage.input_tokens == 0:
            res.usage = Usage(100, 20)
        return res
