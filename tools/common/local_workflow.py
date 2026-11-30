"""Espejo local del workflow `workflow/backup_investigation.asl.json.tftpl`.

Permite desarrollar y evaluar sin AWS. La lógica debe mantenerse idéntica a la
state machine; tests/test_workflow.py ejecuta ambos caminos de decisión y valida
la estructura del ASL.
"""

from __future__ import annotations

import time


def run_local(payload: dict) -> dict:
    from tools.handlers import create_ticket, get_backup_status, get_inventory, send_notification

    started = time.perf_counter()
    rid, req_date = payload["resource_id"], payload["request_date"]

    def done(result: dict) -> dict:
        result["execution"] = {"mode": "local", "duration_ms": round((time.perf_counter() - started) * 1000, 1)}
        return result

    backup = get_backup_status.handler({"resource_id": rid})
    if not backup["ok"]:
        code = backup["error"]["code"]
        return done({"resource_id": rid, "finding": code, "severity": None, "ticket_id": None,
                     "ticket_duplicate": None, "notified": False, "reason": code,
                     "summary": backup["error"]["message"]})
    item = backup["data"]["items"][0]
    if item["compliant"]:
        return done({"resource_id": rid, "finding": "COMPLIANT", "severity": None, "ticket_id": None,
                     "ticket_duplicate": None, "notified": False, "reason": item["reason"],
                     "summary": item["summary"]})

    inv = get_inventory.handler({"resource_id": rid})
    if not inv["ok"]:
        raise RuntimeError("BackupInvestigationFailed: inventario no disponible")
    severity = "P2" if inv["data"]["items"][0]["environment"] == "PROD" else "P3"

    ticket = create_ticket.handler({
        "title": f"Respaldo no conforme: {rid}",
        "description": item["summary"],
        "severity": severity,
        "category": "backup",
        "resource_id": rid,
        "idempotency_key": f"bkinv-{rid}-{req_date}",
    })
    if not ticket["ok"]:
        raise RuntimeError(f"TicketRejected: {ticket['error']['code']}")

    notified = False
    try:
        notif = send_notification.handler({
            "channel": "chat",
            "recipient_group": "ops-oncall",
            "subject": f"[{severity}] Respaldo no conforme {rid}",
            "body": f"{item['summary']} Ticket: {ticket['data']['ticket_id']}",
            "idempotency_key": f"notif-bkinv-{rid}-{req_date}",
        })
        notified = notif["ok"]
    except Exception:  # noqa: BLE001 - igual que el Catch del estado Notify
        notified = False

    return done({"resource_id": rid, "finding": "NON_COMPLIANT", "severity": severity,
                 "ticket_id": ticket["data"]["ticket_id"], "ticket_duplicate": ticket["data"]["duplicate"],
                 "notified": notified, "reason": item["reason"], "summary": item["summary"]})
