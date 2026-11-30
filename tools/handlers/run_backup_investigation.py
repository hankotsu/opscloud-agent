"""Tool: run_backup_investigation — dispara el workflow de investigación de respaldo.

En la nube ejecuta la state machine EXPRESS de Step Functions en modo síncrono
(StartSyncExecution). En local ejecuta el espejo `tools.common.local_workflow`.
"""

from __future__ import annotations

import json
import os
import time

from tools.common import dataset
from tools.common.responses import ToolError, tool_handler
from tools.common.schemas import input_schema

NAME = "run_backup_investigation"


def _run_stepfunctions(arn: str, payload: dict) -> dict:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError

    started = time.perf_counter()
    try:
        res = boto3.client("stepfunctions").start_sync_execution(stateMachineArn=arn, input=json.dumps(payload))
    except (BotoCoreError, ClientError) as e:
        raise ToolError("UPSTREAM_ERROR", f"No se pudo iniciar el workflow: {type(e).__name__}") from e
    if res["status"] != "SUCCEEDED":
        raise ToolError("UPSTREAM_ERROR", f"El workflow terminó en {res['status']}: {res.get('error', '')}",
                        {"execution_arn": res.get("executionArn"), "cause": res.get("cause", "")[:500]})
    out = json.loads(res["output"])
    out["execution"] = {"mode": "stepfunctions", "execution_arn": res.get("executionArn"),
                        "duration_ms": round((time.perf_counter() - started) * 1000, 1)}
    return out


@tool_handler(NAME, input_schema(NAME))
def handler(event: dict) -> dict:
    payload = {"resource_id": event["resource_id"], "request_date": dataset.metadata()["as_of_date"]}
    arn = os.environ.get("STATE_MACHINE_ARN")
    if arn:
        return _run_stepfunctions(arn, payload)
    from tools.common.local_workflow import run_local

    return run_local(payload)
