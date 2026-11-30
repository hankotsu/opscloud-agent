"""Registro único de tools: descripción para el LLM, esquema y handler.

El orquestador construye la especificación de tools para el modelo desde aquí,
por lo que el contrato que ve el LLM y el que valida la Lambda salen del mismo
archivo JSON (sin duplicación).
"""

from __future__ import annotations

import copy
import importlib
from collections.abc import Callable
from dataclasses import dataclass

from tools.common.schemas import input_schema


@dataclass(frozen=True)
class ToolDef:
    name: str
    description: str
    kind: str  # "read" | "action" | "workflow"


TOOLS: dict[str, ToolDef] = {
    t.name: t
    for t in [
        ToolDef(
            "get_inventory",
            "Consulta el inventario de recursos (instancias, volúmenes, bases de datos, file systems, buckets, "
            "balanceadores). Filtra por tipo, ambiente, aplicación, región, estado, etiqueta faltante o volúmenes "
            "sin asociar; si omites resource_type busca en todos los tipos en una sola llamada. Cada item trae "
            "resource_id, type, environment, application, region, state, shape, ocpus, memory_gb, size_gb, "
            "storage_gb, attached_to, created_at y tags. Devuelve total_matched (conteo exacto), count_by_type "
            "e items.",
            "read",
        ),
        ToolDef(
            "get_backup_status",
            "Devuelve el estado de respaldos y si cada recurso cumple su RPO/política. Úsala para preguntas de "
            "cumplimiento de respaldos; con only_non_compliant=true lista solo los incumplimientos. Devuelve "
            "non_compliant_count, count_by_reason (conteo por motivo, p. ej. NO_POLICY) y horas desde el último "
            "respaldo exitoso.",
            "read",
        ),
        ToolDef(
            "get_cost_breakdown",
            "Calcula costos en USD de un periodo (fechas inclusivas) agrupados por servicio, ambiente, aplicación "
            "o recurso, con filtros y comparación opcional contra el periodo anterior. Devuelve total_usd, filas "
            "ordenadas de mayor a menor y delta_pct cuando se compara.",
            "read",
        ),
        ToolDef(
            "create_ticket",
            "Crea un ticket de operación (idempotente). Úsala solo cuando el usuario pida explícitamente registrar "
            "o escalar un problema. Severidad: P1 caída PROD, P2 riesgo alto PROD, P3 no-PROD o medio, P4 informativo.",
            "action",
        ),
        ToolDef(
            "send_notification",
            "Envía una notificación a un grupo (ops-oncall, finops, app-owners) por email o chat (idempotente). "
            "Úsala solo cuando el usuario pida notificar o avisar.",
            "action",
        ),
        ToolDef(
            "run_backup_investigation",
            "Ejecuta el workflow de investigación de respaldo de UN recurso: verifica cumplimiento, enriquece con "
            "inventario, clasifica severidad, crea el ticket y notifica a ops-oncall si no cumple. Úsala cuando "
            "pidan investigar o atender el respaldo de un recurso concreto.",
            "workflow",
        ),
    ]
}


def names() -> list[str]:
    return list(TOOLS)


def orchestrator_filled(name: str) -> list[str]:
    return input_schema(name).get("x-orchestrator-filled", [])


def llm_parameters(name: str) -> dict:
    """Esquema que ve el LLM: sin metadatos ni campos que completa el orquestador."""
    s = copy.deepcopy(input_schema(name))
    hidden = set(s.pop("x-orchestrator-filled", []))
    for k in ("$schema", "title"):
        s.pop(k, None)
    for h in hidden:
        s.get("properties", {}).pop(h, None)
    if "required" in s:
        s["required"] = [r for r in s["required"] if r not in hidden]
    return s


def handler(name: str) -> Callable:
    return importlib.import_module(f"tools.handlers.{name}").handler
