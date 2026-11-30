from __future__ import annotations

from orchestrator.app.config import Settings


def build_provider(settings: Settings):
    if settings.provider == "bedrock":
        from orchestrator.app.providers.bedrock import BedrockProvider

        return BedrockProvider(settings.aws_region, settings.bedrock_models, settings.max_tokens, settings.temperature)
    if settings.provider == "ollama":
        from orchestrator.app.providers.ollama import OllamaProvider

        return OllamaProvider(settings.ollama_host, settings.ollama_models, settings.max_tokens, settings.temperature)
    if settings.provider == "mock":
        from orchestrator.app.providers.mock import ScriptedProvider

        return ScriptedProvider([])
    raise ValueError(f"Proveedor no soportado: {settings.provider}")
