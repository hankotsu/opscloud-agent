"""Tool: get_backup_status — estado y cumplimiento (RPO) de respaldos."""

from __future__ import annotations

from tools.common import dataset
from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema

NAME = "get_backup_status"
BACKUPABLE = {"boot_volume", "block_volume", "db_system", "file_system"}


def evaluate(rec: dict) -> dict:
    """Calcula horas desde el último éxito, cumplimiento y un resumen legible."""
    now = dataset.as_of_dt()
    last_ok = dataset.parse_ts(rec.get("last_success_at"))
    hours = round((now - last_ok).total_seconds() / 3600, 1) if last_ok else None
    if rec["policy"] == "none":
        reason, compliant = "NO_POLICY", False
    elif last_ok is None:
        reason, compliant = "NEVER_SUCCEEDED", False
    elif hours > rec["rpo_hours"]:
        reason = "LAST_ATTEMPT_FAILED" if rec["last_status"] == "FAILED" else "RPO_EXCEEDED"
        compliant = False
    else:
        reason, compliant = "OK", True
    texts = {
        "OK": f"Cumple: último respaldo exitoso hace {hours} h (RPO {rec['rpo_hours']} h, política {rec['policy']}).",
        "NO_POLICY": "No cumple: el recurso no tiene política de respaldo asignada.",
        "NEVER_SUCCEEDED": f"No cumple: política {rec['policy']} asignada pero sin ningún respaldo exitoso.",
        "LAST_ATTEMPT_FAILED": (
            f"No cumple: el último intento falló ({rec.get('last_error', 'sin detalle')}); "
            f"último éxito hace {hours} h, RPO {rec['rpo_hours']} h."
        ),
        "RPO_EXCEEDED": f"No cumple: último respaldo exitoso hace {hours} h, supera el RPO de {rec['rpo_hours']} h.",
    }
    return {
        "resource_id": rec["resource_id"],
        "resource_type": rec["resource_type"],
        "environment": rec["environment"],
        "application": rec["application"],
        "policy": rec["policy"],
        "rpo_hours": rec["rpo_hours"],
        "retention_days": rec["retention_days"],
        "last_status": rec["last_status"],
        "last_attempt_at": rec["last_attempt_at"],
        "last_success_at": rec["last_success_at"],
        "hours_since_last_success": hours,
        "backup_size_gb": rec["backup_size_gb"],
        "compliant": compliant,
        "reason": reason,
        "summary": f"{rec['resource_id']} ({rec['environment']}): {texts[reason]}",
    }


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    limit = event.get("limit", 25)
    if "resource_id" in event:
        rid = event["resource_id"]
        rec = dataset.backups_by_id().get(rid)
        if rec is None:
            inv = dataset.inventory_by_id().get(rid)
            if inv is None:
                raise ToolError("NOT_FOUND", f"No existe el recurso '{rid}'.")
            if inv["type"] == "compute":
                boot = [b for b in dataset.backups_by_id().values()
                        if dataset.inventory_by_id().get(b["resource_id"], {}).get("attached_to") == rid]
                raise ToolError(
                    "NOT_APPLICABLE",
                    f"'{rid}' es una instancia; los respaldos se toman sobre sus volúmenes.",
                    {"related_resources": [b["resource_id"] for b in boot]},
                )
            raise ToolError("NOT_APPLICABLE", f"El tipo '{inv['type']}' de '{rid}' no tiene respaldos gestionados.")
        evaluated = [evaluate(rec)]
    else:
        evaluated = []
        for rec in dataset.backups_by_id().values():
            if "environment" in event and rec["environment"] != event["environment"]:
                continue
            if "application" in event and rec["application"] != event["application"]:
                continue
            ev = evaluate(rec)
            if event.get("only_non_compliant") and ev["compliant"]:
                continue
            evaluated.append(ev)
    evaluated.sort(key=lambda x: (x["compliant"], x["resource_id"]))
    count_by_reason: dict[str, int] = {}
    for e in evaluated:
        count_by_reason[e["reason"]] = count_by_reason.get(e["reason"], 0) + 1
    items = evaluated[:limit]
    return {
        "as_of": dataset.metadata()["as_of"],
        "total_matched": len(evaluated),
        "non_compliant_count": sum(1 for e in evaluated if not e["compliant"]),
        "count_by_reason": count_by_reason,
        "returned": len(items),
        "truncated": len(evaluated) > limit,
        "items": items,
    }
