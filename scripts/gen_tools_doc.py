"""Genera docs/02_catalogo_tools.md desde los esquemas JSON (fuente única de verdad)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import registry  # noqa: E402
from tools.common.responses import ERROR_CODES  # noqa: E402
from tools.common.schemas import input_schema, output_schema  # noqa: E402

ERR_DESC = {
    "VALIDATION_ERROR": "La entrada no cumple el esquema (o regla de negocio de formato).",
    "NOT_FOUND": "El recurso pedido no existe. `details.similar_ids` sugiere IDs parecidos.",
    "NOT_APPLICABLE": "La operación no aplica a ese tipo de recurso (p. ej. respaldo de un bucket).",
    "OUT_OF_RANGE": "Fechas fuera de la cobertura de datos (`details.coverage`).",
    "CONFLICT": "Misma `idempotency_key` reutilizada con contenido distinto.",
    "UPSTREAM_ERROR": "Falló un servicio del que depende la tool (SNS, Step Functions, Lambda).",
    "INTERNAL": "Error no controlado dentro de la tool.",
}


def fmt_type(p: dict) -> str:
    t = p.get("type", "")
    t = "/".join(t) if isinstance(t, list) else t
    extra = []
    if "enum" in p:
        extra.append("enum: " + ", ".join(f"`{e}`" for e in p["enum"]))
    if "format" in p:
        extra.append(f"formato {p['format']}")
    for k, label in (("minimum", "mín"), ("maximum", "máx"), ("minLength", "long. mín"), ("maxLength", "long. máx")):
        if k in p:
            extra.append(f"{label} {p[k]}")
    if "pattern" in p:
        extra.append(f"patrón `{p['pattern']}`")
    return f"{t}" + (f" ({'; '.join(extra)})" if extra else "")


def main() -> None:
    out = ["# Catálogo de tools", "",
           "> Generado por `scripts/gen_tools_doc.py` desde `tools/schemas/*.json`. No editar a mano.", "",
           "Todas las tools son funciones AWS Lambda (Python 3.12, arm64) con el mismo **envelope** de respuesta:",
           "", "```json",
           json.dumps({"ok": True, "data": {"...": "..."}, "error": None,
                       "meta": {"tool": "get_inventory", "contract_version": "1.0", "as_of": "2026-11-30T12:00:00Z",
                                "duration_ms": 1.2}}, indent=2, ensure_ascii=False),
           "```", "", "## Resumen", "", "| Tool | Tipo | Idempotente | Usada por el workflow |", "|---|---|---|---|"]
    wf = {"get_backup_status", "get_inventory", "create_ticket", "send_notification"}
    for n in registry.names():
        t = registry.TOOLS[n]
        idem = "Sí (`idempotency_key`)" if registry.orchestrator_filled(n) else (
            "Sí (clave derivada del recurso y la fecha)" if n == "run_backup_investigation" else "N/A (lectura)")
        out.append(f"| `{n}` | {t.kind} | {idem} | {'Sí' if n in wf else 'No'} |")
    out += ["", "## Códigos de error", "", "| Código | ¿Reintentable? | Significado |", "|---|---|---|"]
    for code, retry in ERROR_CODES.items():
        out.append(f"| `{code}` | {'Sí' if retry else 'No'} | {ERR_DESC[code]} |")
    for n in registry.names():
        s = input_schema(n)
        req = set(s.get("required", []))
        filled = set(s.get("x-orchestrator-filled", []))
        out += ["", f"## `{n}`", "", registry.TOOLS[n].description, "", "**Entrada**", "",
                "| Campo | Tipo | Obligatorio | Descripción |", "|---|---|---|---|"]
        for k, p in s.get("properties", {}).items():
            ob = "Sí (lo completa el orquestador)" if k in filled else ("Sí" if k in req else "No")
            out.append(f"| `{k}` | {fmt_type(p)} | {ob} | {p.get('description', '')} |")
        o = output_schema(n)
        out += ["", "**Salida (`data`)** — campos garantizados: " +
                ", ".join(f"`{k}`" for k in o.get("required", [])), "",
                "<details><summary>Esquema para el LLM (lo que recibe en toolConfig)</summary>", "", "```json",
                json.dumps(registry.llm_parameters(n), indent=2, ensure_ascii=False), "```", "", "</details>"]
    path = ROOT / "docs" / "02_catalogo_tools.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
