"""Proveedor AWS Bedrock vía Converse API (tool use nativo, mismo código para cualquier modelo)."""

from __future__ import annotations

from orchestrator.app.providers.base import ProviderResponse, ToolCall, ToolSpec, Usage


def to_bedrock_messages(messages: list[dict]) -> list[dict]:
    out: list[dict] = []
    for m in messages:
        if m["role"] == "user":
            block = {"role": "user", "content": [{"text": m["content"]}]}
        elif m["role"] == "assistant":
            content = []
            if m.get("content"):
                content.append({"text": m["content"]})
            for tc in m.get("tool_calls", []):
                content.append({"toolUse": {"toolUseId": tc.id, "name": tc.name, "input": tc.arguments}})
            if not content:
                continue
            block = {"role": "assistant", "content": content}
        elif m["role"] == "tool":
            env = m["content"]
            block = {"role": "user", "content": [{"toolResult": {
                "toolUseId": m["tool_call_id"],
                "content": [{"json": env}],
                "status": "success" if env.get("ok") else "error",
            }}]}
        else:
            raise ValueError(f"rol desconocido: {m['role']}")
        # Bedrock exige alternancia de roles: fusiona mensajes consecutivos del mismo rol.
        if out and out[-1]["role"] == block["role"]:
            out[-1]["content"].extend(block["content"])
        else:
            out.append(block)
    return out


class BedrockProvider:
    name = "bedrock"

    def __init__(self, region: str, models: dict, max_tokens: int = 1024, temperature: float = 0.0, client=None):
        if client is None:
            import boto3
            from botocore.config import Config

            client = boto3.client("bedrock-runtime", region_name=region,
                                  config=Config(read_timeout=90, retries={"max_attempts": 4, "mode": "adaptive"}))
        self.client = client
        self.models = models
        self.max_tokens = max_tokens
        self.temperature = temperature

    def model_id(self, tier: str) -> str:
        return self.models[tier]

    def chat(self, tier: str, system: str, messages: list[dict], tools: list[ToolSpec]) -> ProviderResponse:
        kwargs = {
            "modelId": self.model_id(tier),
            "system": [{"text": system}],
            "messages": to_bedrock_messages(messages),
            "inferenceConfig": {"maxTokens": self.max_tokens, "temperature": self.temperature},
        }
        if tools:
            kwargs["toolConfig"] = {"tools": [
                {"toolSpec": {"name": t.name, "description": t.description, "inputSchema": {"json": t.parameters}}}
                for t in tools
            ]}
        res = self.client.converse(**kwargs)
        content = res["output"]["message"]["content"]
        text = "".join(c["text"] for c in content if "text" in c)
        calls = [ToolCall(c["toolUse"]["toolUseId"], c["toolUse"]["name"], c["toolUse"].get("input") or {})
                 for c in content if "toolUse" in c]
        u = res.get("usage", {})
        return ProviderResponse(text=text, tool_calls=calls,
                                usage=Usage(u.get("inputTokens", 0), u.get("outputTokens", 0)),
                                stop_reason=res.get("stopReason"), model_id=kwargs["modelId"])
