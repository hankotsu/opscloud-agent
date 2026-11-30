"""Configuración por variables de entorno (sin secretos en código).

En AWS la identidad viene del rol IAM de la Lambda; en local, de tu perfil
AWS SSO (`AWS_PROFILE`). La única credencial opcional es `OPSCLOUD_API_KEY`
para proteger la API local; en la nube la Function URL usa AWS_IAM.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _bool(v: str | None, default: bool) -> bool:
    return default if v is None else v.strip().lower() in {"1", "true", "yes", "si", "sí"}


@dataclass
class Settings:
    provider: str = "ollama"  # bedrock | ollama | mock
    tool_mode: str = "local"  # local | lambda
    tool_prefix: str = "opscloud-dev"
    aws_region: str = "us-east-2"
    bedrock_models: dict = field(default_factory=dict)
    ollama_host: str = "http://localhost:11434"
    ollama_models: dict = field(default_factory=dict)
    max_steps: int = 8
    max_tokens: int = 1024
    temperature: float = 0.0
    escalate_on_failure: bool = True
    self_correct: bool = True
    api_key: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        e = os.environ.get
        return cls(
            provider=e("OPSCLOUD_PROVIDER", "ollama"),
            tool_mode=e("OPSCLOUD_TOOL_MODE", "local"),
            tool_prefix=e("OPSCLOUD_TOOL_PREFIX", "opscloud-dev"),
            aws_region=e("AWS_REGION", e("AWS_DEFAULT_REGION", "us-east-2")),
            # Verifica los IDs / inference profiles habilitados en tu cuenta: Bedrock > Model catalog.
            bedrock_models={
                "small": e("BEDROCK_MODEL_SMALL", "us.amazon.nova-2-lite-v1:0"),
                "large": e("BEDROCK_MODEL_LARGE", "us.anthropic.claude-sonnet-4-6"),
            },
            ollama_host=e("OLLAMA_HOST", "http://localhost:11434"),
            ollama_models={
                "small": e("OLLAMA_MODEL_SMALL", "qwen2.5:3b"),
                "large": e("OLLAMA_MODEL_LARGE", "qwen2.5:7b"),
            },
            max_steps=int(e("OPSCLOUD_MAX_STEPS", "8")),
            max_tokens=int(e("OPSCLOUD_MAX_TOKENS", "1024")),
            temperature=float(e("OPSCLOUD_TEMPERATURE", "0")),
            escalate_on_failure=_bool(e("OPSCLOUD_ESCALATE"), True),
            self_correct=_bool(e("OPSCLOUD_SELF_CORRECT"), True),
            api_key=e("OPSCLOUD_API_KEY") or None,
        )
