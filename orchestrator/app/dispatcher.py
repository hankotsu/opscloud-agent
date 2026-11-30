"""Despacho de tools: en proceso (local) o invocando la Lambda correspondiente."""

from __future__ import annotations

import hashlib
import json
import time

from tools import registry


def _error(name: str, code: str, message: str) -> dict:
    return {"ok": False, "data": None,
            "error": {"code": code, "message": message, "retryable": code in {"UPSTREAM_ERROR", "INTERNAL"},
                      "details": {}},
            "meta": {"tool": name, "contract_version": "1.0", "as_of": None, "duration_ms": 0.0}}


def idempotency_key(name: str, args: dict) -> str:
    """Clave determinística: la misma acción con los mismos argumentos no se duplica."""
    canon = json.dumps({"tool": name, "args": args}, sort_keys=True, ensure_ascii=False)
    return f"agent-{name}-{hashlib.sha256(canon.encode()).hexdigest()[:24]}"


class ToolDispatcher:
    def __init__(self, mode: str = "local", prefix: str = "opscloud-dev", lambda_client=None,
                 region: str | None = None):
        self.mode = mode
        self.prefix = prefix
        self._client = lambda_client
        self.region = region

    @property
    def client(self):
        if self._client is None:
            import boto3
            from botocore.config import Config

            self._client = boto3.client("lambda", region_name=self.region,
                                        config=Config(read_timeout=70, retries={"max_attempts": 3, "mode": "standard"}))
        return self._client

    def prepare(self, name: str, args: dict) -> dict:
        args = dict(args or {})
        for f in registry.orchestrator_filled(name):
            args.pop(f, None)
        base = dict(args)
        for f in registry.orchestrator_filled(name):
            if f == "idempotency_key":
                args[f] = idempotency_key(name, base)
        return args

    def call(self, name: str, args: dict) -> tuple[dict, float]:
        started = time.perf_counter()
        if name not in registry.TOOLS:
            return _error(name, "VALIDATION_ERROR", f"La tool '{name}' no existe. Disponibles: {registry.names()}"), 0.0
        payload = self.prepare(name, args)
        try:
            if self.mode == "lambda":
                res = self.client.invoke(FunctionName=f"{self.prefix}-{name}", InvocationType="RequestResponse",
                                         Payload=json.dumps(payload).encode())
                body = json.loads(res["Payload"].read() or b"{}")
                if res.get("FunctionError"):
                    env = _error(name, "UPSTREAM_ERROR", f"La Lambda falló: {body.get('errorType', 'desconocido')}")
                else:
                    env = body
            else:
                env = registry.handler(name)(payload, None)
        except Exception as e:  # noqa: BLE001 - el agente debe recibir un envelope siempre
            env = _error(name, "UPSTREAM_ERROR", f"No se pudo invocar la tool: {type(e).__name__}")
        return env, round((time.perf_counter() - started) * 1000, 1)
