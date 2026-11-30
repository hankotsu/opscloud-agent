"""Tool: send_notification — notifica a un grupo (SNS en la nube, archivo en local), idempotente."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema
from tools.common.store import get_store

NAME = "send_notification"


def _deliver(event: dict, message_id: str) -> None:
    topic = os.environ.get("NOTIFY_TOPIC_ARN")
    if topic:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            boto3.client("sns").publish(
                TopicArn=topic,
                Subject=event["subject"][:100],
                Message=event["body"],
                MessageAttributes={
                    "channel": {"DataType": "String", "StringValue": event["channel"]},
                    "recipient_group": {"DataType": "String", "StringValue": event["recipient_group"]},
                    "message_id": {"DataType": "String", "StringValue": message_id},
                },
            )
        except (BotoCoreError, ClientError) as e:
            raise ToolError("UPSTREAM_ERROR", f"SNS no aceptó el mensaje: {type(e).__name__}") from e
        return
    outbox = Path(os.environ.get("OPSCLOUD_LOCAL_OUTBOX", ".local_outbox.jsonl"))
    outbox.parent.mkdir(parents=True, exist_ok=True)
    with outbox.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"message_id": message_id, **{k: event[k] for k in
                            ("channel", "recipient_group", "subject", "body")}}, ensure_ascii=False) + "\n")


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    key = event["idempotency_key"]
    message_id = "MSG-" + hashlib.sha256(key.encode()).hexdigest()[:10].upper()
    store = get_store()
    record, created = store.put_if_absent(f"notif#{key}", {
        "message_id": message_id, "status": "PENDING",
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    duplicate = not created and record.get("status") == "SENT"
    if not duplicate:  # nueva, o un intento previo quedó PENDING (falló la entrega): reintenta
        _deliver(event, message_id)
        store.update(f"notif#{key}", {"status": "SENT"})
    return {
        "message_id": message_id,
        "delivered": True,
        "duplicate": duplicate,
        "channel": event["channel"],
        "recipient_group": event["recipient_group"],
    }
