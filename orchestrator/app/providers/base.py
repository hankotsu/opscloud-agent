"""Interfaz común de proveedores LLM con tool calling.

Formato interno de mensajes (independiente del proveedor):
  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [ToolCall, ...]}
  {"role": "tool", "tool_call_id": str, "name": str, "content": dict}   # envelope de la tool
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class ToolSpec:
    name: str
    description: str
    parameters: dict


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: Usage) -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens


@dataclass
class ProviderResponse:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: Usage = field(default_factory=Usage)
    stop_reason: str | None = None
    model_id: str | None = None


class LLMProvider(Protocol):
    name: str

    def model_id(self, tier: str) -> str: ...

    def chat(self, tier: str, system: str, messages: list[dict], tools: list[ToolSpec]) -> ProviderResponse: ...
