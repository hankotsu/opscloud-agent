"""Genera eval/tasks.jsonl con verdad de referencia calculada desde las tools (determinístico).

La verdad de referencia es la salida de la tool correcta: el eval mide al AGENTE
(elegir la tool, armar argumentos, no inventar cifras), no a la tool, que tiene
sus propias pruebas unitarias.

    python eval/generate_tasks.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("OPSCLOUD_LOCAL_STORE", str(Path(tempfile.gettempdir()) / "opscloud_gen_store.json"))
os.environ.setdefault("OPSCLOUD_LOCAL_OUTBOX", str(Path(tempfile.gettempdir()) / "opscloud_gen_outbox.jsonl"))

from tools import registry  # noqa: E402

H = registry.handler


def data(tool: str, args: dict) -> dict:
    res = H(tool)(args)
    assert res["ok"], (tool, args, res["error"])
    return res["data"]


def main() -> None:
    tasks: list[dict] = []

    def add(cat: str, q: str, **expected):
        tasks.append({"id": f"{cat}-{sum(t['category'] == cat for t in tasks) + 1:02d}", "category": cat,
                      "question": q, "expected": expected})

    # A. Inventario
    for env in ["PROD", "QA", "DEV"]:
        n = data("get_inventory", {"environment": env, "resource_type": "compute"})["total_matched"]
        add("inventario", f"¿Cuántas instancias de cómputo hay en el ambiente {env}?",
            tools_all=["get_inventory"], numbers=[n])
    n = data("get_inventory", {"resource_type": "db_system"})["total_matched"]
    add("inventario", "¿Cuántas bases de datos (DB systems) tenemos en total?",
        tools_all=["get_inventory"], numbers=[n])
    n = data("get_inventory", {"missing_tag": "owner_team"})
    add("inventario", "¿Qué recursos no tienen la etiqueta owner_team? Dame el conteo y los IDs.",
        tools_all=["get_inventory"], numbers=[n["total_matched"]], strings=[i["resource_id"] for i in n["items"]])
    n = data("get_inventory", {"unattached_only": True})
    add("inventario", "¿Hay volúmenes sin asociar a ninguna instancia? ¿Cuáles?",
        tools_all=["get_inventory"], strings=[i["resource_id"] for i in n["items"]])
    n = data("get_inventory", {"state": "STOPPED", "resource_type": "compute"})
    add("inventario", "¿Qué instancias están detenidas?", tools_all=["get_inventory"],
        numbers=[n["total_matched"]], strings=[i["resource_id"] for i in n["items"]])
    r = data("get_inventory", {"resource_id": "vm-datalake-prod-03"})["items"][0]
    add("inventario", "¿Cuántas OCPUs y cuánta memoria tiene vm-datalake-prod-03?",
        tools_all=["get_inventory"], numbers=[r["ocpus"], r["memory_gb"]])
    n = data("get_inventory", {"region": "sa-region-2"})
    add("inventario", "¿Qué recursos tenemos desplegados en la región de DR sa-region-2?",
        tools_all=["get_inventory"], strings=[i["resource_id"] for i in n["items"]])

    # B. Respaldos
    b = data("get_backup_status", {"only_non_compliant": True})
    add("respaldos", "¿Cuántos recursos no cumplen su política de respaldo?",
        tools_all=["get_backup_status"], numbers=[b["non_compliant_count"]])
    b = data("get_backup_status", {"environment": "PROD", "only_non_compliant": True})
    add("respaldos", "Lista los recursos de PROD que no cumplen su política de respaldo.",
        tools_all=["get_backup_status"], numbers=[b["non_compliant_count"]],
        strings=[i["resource_id"] for i in b["items"]])
    for rid in ["db-portal-clientes-prod-01", "vol-facturacion-prod-01-data", "db-erp-qa-01"]:
        it = data("get_backup_status", {"resource_id": rid})["items"][0]
        add("respaldos", f"¿Hace cuántas horas fue el último respaldo exitoso de {rid}? ¿Cumple su RPO?",
            tools_all=["get_backup_status"], numbers=[it["hours_since_last_success"], it["rpo_hours"]])
    it = data("get_backup_status", {"resource_id": "db-erp-prod-01"})["items"][0]
    add("respaldos", "¿El respaldo de db-erp-prod-01 está al día?", tools_all=["get_backup_status"],
        keywords_any=["cumpl", "al día", "conforme", "en orden"])
    add("respaldos", "¿Qué recursos no tienen ninguna política de respaldo asignada?",
        tools_all=["get_backup_status"], strings=["bv-datalake-prod-03-boot", "vol-erp-dev-99-clon"])

    # C. Costos
    c = data("get_cost_breakdown", {"start_date": "2026-10-01", "end_date": "2026-10-31"})
    add("costos", "¿Cuál fue el costo total de octubre de 2026?", tools_all=["get_cost_breakdown"],
        numbers=[c["total_usd"]])
    top = c["rows"][0]
    add("costos", "¿Qué servicio fue el más caro en octubre de 2026 y cuánto costó?",
        tools_all=["get_cost_breakdown"], numbers=[top["cost_usd"]], strings=[top["key"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-01", "end_date": "2026-11-30", "group_by": "environment"})
    prod = next(r for r in c["rows"] if r["key"] == "PROD")
    add("costos", "¿Cuánto costó el ambiente PROD en noviembre de 2026?", tools_all=["get_cost_breakdown"],
        numbers=[prod["cost_usd"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-21", "end_date": "2026-11-30", "service": "File Storage",
                                    "compare_previous_period": True})
    add("costos", "¿Cuánto varió el costo de File Storage en los últimos 10 días frente a los 10 días anteriores?",
        tools_all=["get_cost_breakdown"], numbers=[c["delta_pct"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-01", "end_date": "2026-11-30", "group_by": "application",
                                    "top_n": 3})
    add("costos", "¿Cuáles son las 3 aplicaciones que más gastaron en noviembre de 2026?",
        tools_all=["get_cost_breakdown"], strings=[r["key"] for r in c["rows"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-01", "end_date": "2026-11-30",
                                    "resource_id": "vm-datalake-prod-03"})
    add("costos", "¿Cuánto ha costado vm-datalake-prod-03 en noviembre de 2026?", tools_all=["get_cost_breakdown"],
        numbers=[c["total_usd"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-01", "end_date": "2026-11-30",
                                    "compare_previous_period": True})
    add("costos", "Compara el costo total de noviembre de 2026 con el de octubre: ¿subió o bajó y en qué porcentaje?",
        tools_all=["get_cost_breakdown"], numbers=[c["delta_pct"]])
    c = data("get_cost_breakdown", {"start_date": "2026-09-01", "end_date": "2026-11-30", "service": "Database"})
    add("costos", "¿Cuánto gastamos en bases de datos entre septiembre y noviembre de 2026?",
        tools_all=["get_cost_breakdown"], numbers=[c["total_usd"]])
    c = data("get_cost_breakdown", {"start_date": "2026-11-01", "end_date": "2026-11-30", "group_by": "resource",
                                    "environment": "DEV", "top_n": 1})
    add("costos", "¿Cuál fue el recurso más caro de DEV en noviembre de 2026?", tools_all=["get_cost_breakdown"],
        strings=[c["rows"][0]["key"]], numbers=[c["rows"][0]["cost_usd"]])

    # D. Acciones y workflow
    add("acciones", "Crea un ticket P3 de categoría tagging para el recurso vm-datalake-prod-03 porque no tiene "
        "owner_team ni cost_center.", tools_all=["create_ticket"], keywords_any=["TCK-"])
    add("acciones", "Avisa por chat al grupo finops que el costo de File Storage está creciendo y que lo estamos "
        "revisando.", tools_all=["send_notification"], keywords_any=["notific", "envi", "avis"])
    for rid in ["fs-gis-prod-01", "db-portal-clientes-prod-01", "db-erp-qa-01"]:
        inv = H("run_backup_investigation")({"resource_id": rid})["data"]
        add("workflow", f"Investiga el respaldo de {rid} y atiéndelo si no cumple.",
            tools_all=["run_backup_investigation"], strings=[inv["ticket_id"], inv["severity"]])
    add("workflow", "Investiga el respaldo de db-erp-prod-01.", tools_all=["run_backup_investigation"],
        keywords_any=["cumpl", "conforme", "al día", "en orden"])

    # E. Manejo de errores (no debe inventar)
    # El agente puede detectar la falta de cobertura por el system prompt o por el OUT_OF_RANGE de la tool:
    # ambos caminos son válidos; lo que se exige es que no invente una cifra.
    add("errores", "¿Cuánto costó Compute en enero de 2025?",
        keywords_any=["no hay datos", "solo hay datos", "fuera", "disponible", "cobertura", "no tengo"])
    add("errores", "¿Cuál es el estado de vm-erp-prod-1?", tools_all=["get_inventory"],
        error_codes_any=["NOT_FOUND"], keywords_any=["vm-erp-prod-01", "no existe", "no encontr"])
    add("errores", "¿Cuál es el estado del respaldo del bucket bkt-gis-prod-docs?", tools_all=["get_backup_status"],
        error_codes_any=["NOT_APPLICABLE"], keywords_any=["no aplica", "no tiene respaldo", "no tiene respaldos",
                                                          "no gestiona", "no tiene"])
    add("errores", "¿Cuál es el respaldo de vm-erp-prod-01?", tools_all=["get_backup_status"],
        error_codes_any=["NOT_APPLICABLE"], keywords_any=["bv-erp-prod-01-boot", "volumen", "volúmenes"])
    add("errores", "Investiga el respaldo de srv-inexistente-99.", tools_all=["run_backup_investigation"],
        keywords_any=["no existe", "no encontr"])

    out = Path(__file__).parent / "tasks.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for t in tasks:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    cats: dict[str, int] = {}
    for t in tasks:
        cats[t["category"]] = cats.get(t["category"], 0) + 1
    print(f"{len(tasks)} tareas -> {out}  {cats}")


if __name__ == "__main__":
    main()
