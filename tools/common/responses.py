"""Envelope común de respuesta de todas las tools (contrato estable)."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from functools import wraps
from typing import Any

from tools.common import dataset
from tools.common.validator import validate

TOOL_CONTRACT_VERSION = "1.0"

# Códigos de error del contrato. `retryable` indica si reintentar con la misma entrada tiene sentido.
ERROR_CODES = {
    "VALIDATION_ERROR": False,  # la entrada no cumple el esquema
    "NOT_FOUND": False,  # el recurso pedido no existe
    "NOT_APPLICABLE": False,  # la operación no aplica a ese tipo de recurso
    "OUT_OF_RANGE": False,  # fechas fuera de la cobertura de datos
    "CONFLICT": False,  # misma idempotency_key con contenido distinto
    "UPSTREAM_ERROR": True,  # falla de un servicio del que depende la tool
    "INTERNAL": True,  # error no controlado
}

log = logging.getLogger("opscloud.tools")
if not log.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False


class ToolError(Exception):
    def __init__(self, code: str, message: str, details: dict | None = None):
        assert code in ERROR_CODES, code
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def _meta(tool: str, started: float) -> dict:
    return {
        "tool": tool,
        "contract_version": TOOL_CONTRACT_VERSION,
        "as_of": dataset.metadata()["as_of"],
        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
    }


def ok(tool: str, data: dict, started: float) -> dict:
    return {"ok": True, "data": data, "error": None, "meta": _meta(tool, started)}


def fail(tool: str, code: str, message: str, started: float, details: dict | None = None) -> dict:
    return {
        "ok": False,
        "data": None,
        "error": {"code": code, "message": message, "retryable": ERROR_CODES[code], "details": details or {}},
        "meta": _meta(tool, started),
    }


def tool_handler(name: str, schema: dict) -> Callable:
    """Decorador: valida la entrada, mapea excepciones al envelope y emite un log estructurado."""

    def deco(fn: Callable[[dict], dict]) -> Callable:
        @wraps(fn)
        def handler(event: Any, context: Any = None) -> dict:
            started = time.perf_counter()
            event = event if event is not None else {}
            if isinstance(event, str):
                try:
                    event = json.loads(event)
                except json.JSONDecodeError:
                    event = {"_raw": event}
            errs = validate(event, schema)
            if errs:
                res = fail(name, "VALIDATION_ERROR", "; ".join(errs[:5]), started)
            else:
                try:
                    res = ok(name, fn(event), started)
                except ToolError as e:
                    res = fail(name, e.code, e.message, started, e.details)
                except Exception as e:  # noqa: BLE001 - frontera de la tool
                    log.exception("tool_unhandled_error")
                    res = fail(name, "INTERNAL", f"Error interno: {type(e).__name__}", started)
            log.info(json.dumps({
                "event": "tool_call", "tool": name, "ok": res["ok"],
                "error_code": (res["error"] or {}).get("code"),
                "duration_ms": res["meta"]["duration_ms"],
                "request_id": getattr(context, "aws_request_id", None),
            }))
            return res

        handler.tool_name = name  # type: ignore[attr-defined]
        return handler

    return deco
