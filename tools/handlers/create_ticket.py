"""Tool: create_ticket — crea un ticket de operación de forma idempotente."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime

from tools.common import dataset
from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema
from tools.common.store import get_store

NAME = "create_ticket"
CONTENT_FIELDS = ("title", "description", "severity", "category", "resource_id")


def _payload_hash(event: dict) -> str:
    content = {k: event.get(k) for k in CONTENT_FIELDS}
    return hashlib.sha256(json.dumps(content, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    if "resource_id" in event and event["resource_id"] not in dataset.inventory_by_id():
        raise ToolError("NOT_FOUND", f"No existe el recurso '{event['resource_id']}'; no se creó el ticket.")
    key = event["idempotency_key"]
    ticket_id = "TCK-" + hashlib.sha256(key.encode()).hexdigest()[:8].upper()
    item = {
        "ticket_id": ticket_id,
        "status": "OPEN",
        "severity": event["severity"],
        "category": event.get("category", "other"),
        "title": event["title"],
        "description": event["description"],
        "resource_id": event.get("resource_id", ""),
        "payload_hash": _payload_hash(event),
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    stored, created = get_store().put_if_absent(f"ticket#{key}", item)
    if not created and stored.get("payload_hash") != item["payload_hash"]:
        raise ToolError("CONFLICT", "La idempotency_key ya se usó con un contenido distinto.",
                        {"ticket_id": stored.get("ticket_id")})
    return {
        "ticket_id": stored["ticket_id"],
        "status": stored["status"],
        "severity": stored["severity"],
        "category": stored.get("category", "other"),
        "resource_id": stored.get("resource_id") or None,
        "created": created,
        "duplicate": not created,
        "created_at": stored["created_at"],
    }
