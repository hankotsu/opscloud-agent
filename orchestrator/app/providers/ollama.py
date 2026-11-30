"""Proveedor Ollama local (/api/chat con tools). Sin dependencias: usa urllib."""

from __future__ import annotations

import json
import urllib.request
import uuid

from orchestrator.app.providers.base import ProviderResponse, ToolCall, ToolSpec, Usage


def to_ollama_messages(system: str, messages: list[dict]) -> list[dict]:
    out = [{"role": "system", "content": system}]
    for m in messages:
        if m["role"] == "user":
            out.append({"role": "user", "content": m["content"]})
        elif m["role"] == "assistant":
            msg = {"role": "assistant", "content": m.get("content") or ""}
            if m.get("tool_calls"):
                msg["tool_calls"] = [{"function": {"name": tc.name, "arguments": tc.arguments}}
                                     for tc in m["tool_calls"]]
            out.append(msg)
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_name": m["name"],
                        "content": json.dumps(m["content"], ensure_ascii=False)})
    return out


class OllamaProvider:
    name = "ollama"

    def __init__(self, host: str, models: dict, max_tokens: int = 1024, temperature: float = 0.0,
                 timeout: int = 300, num_ctx: int = 8192):
        self.host = host.rstrip("/")
        self.models = models
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.timeout = timeout
        self.num_ctx = num_ctx

    def model_id(self, tier: str) -> str:
        return self.models[tier]

    def chat(self, tier: str, system: str, messages: list[dict], tools: list[ToolSpec]) -> ProviderResponse:
        body = {
            "model": self.model_id(tier),
            "messages": to_ollama_messages(system, messages),
            "stream": False,
            "options": {"temperature": self.temperature, "num_predict": self.max_tokens, "num_ctx": self.num_ctx},
        }
        if tools:
            body["tools"] = [{"type": "function", "function": {
                "name": t.name, "description": t.description, "parameters": t.parameters}} for t in tools]
        if not self.host.startswith(("http://", "https://")):
            raise ValueError("OLLAMA_HOST debe ser http(s)")
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(body).encode(),  # noqa: S310
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:  # noqa: S310 - esquema validado arriba
            res = json.loads(r.read())
        msg = res.get("message", {})
        calls = []
        for tc in msg.get("tool_calls") or []:
            fn = tc.get("function", {})
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {"_raw": args}
            calls.append(ToolCall(id=f"call_{uuid.uuid4().hex[:12]}", name=fn.get("name", ""), arguments=args))
        return ProviderResponse(
            text=msg.get("content") or "",
            tool_calls=calls,
            usage=Usage(res.get("prompt_eval_count", 0), res.get("eval_count", 0)),
            stop_reason=res.get("done_reason"),
            model_id=body["model"],
        )
