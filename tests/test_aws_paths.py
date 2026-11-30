"""Caminos AWS (DynamoDB, SNS, Step Functions, Lambda, Bedrock) con botocore Stubber: sin red ni credenciales."""

import io
import json

import boto3
import pytest
from botocore.stub import ANY, Stubber

from orchestrator.app.dispatcher import ToolDispatcher
from orchestrator.app.providers.base import ToolSpec
from orchestrator.app.providers.bedrock import BedrockProvider
from tools.common import store


@pytest.fixture
def aws_env(monkeypatch):
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")


def test_dynamo_store_conditional_put(aws_env):
    ds = store.DynamoStore("tickets")
    client = ds.table.meta.client
    with Stubber(client) as st:
        st.add_response("put_item", {}, {"TableName": "tickets", "Item": ANY,
                                         "ConditionExpression": "attribute_not_exists(pk)"})
        item, created = ds.put_if_absent("ticket#k1", {"ticket_id": "TCK-1"})
        assert created
        st.add_client_error("put_item", service_error_code="ConditionalCheckFailedException")
        st.add_response("get_item", {"Item": {"pk": {"S": "ticket#k1"}, "ticket_id": {"S": "TCK-1"}}},
                        {"TableName": "tickets", "Key": {"pk": "ticket#k1"}, "ConsistentRead": True})
        item, created = ds.put_if_absent("ticket#k1", {"ticket_id": "TCK-2"})
        assert not created and item == {"ticket_id": "TCK-1"}


def test_sns_failure_maps_to_upstream_error(aws_env, monkeypatch):
    monkeypatch.setenv("NOTIFY_TOPIC_ARN", "arn:aws:sns:us-east-1:111111111111:t")
    sns = boto3.client("sns")
    monkeypatch.setattr(boto3, "client", lambda *a, **k: sns)
    from tools.handlers import send_notification

    with Stubber(sns) as st:
        st.add_client_error("publish", service_error_code="InternalError")
        res = send_notification.handler({"channel": "email", "recipient_group": "finops", "subject": "Hola",
                                         "body": "x", "idempotency_key": "abcdefgh1"})
    assert res["error"]["code"] == "UPSTREAM_ERROR" and res["error"]["retryable"] is True


def test_investigation_uses_step_functions_when_configured(aws_env, monkeypatch):
    monkeypatch.setenv("STATE_MACHINE_ARN", "arn:aws:states:us-east-1:111111111111:stateMachine:sm")
    sfn = boto3.client("stepfunctions")
    monkeypatch.setattr(boto3, "client", lambda *a, **k: sfn)
    from tools.handlers import run_backup_investigation

    out = {"resource_id": "fs-gis-prod-01", "finding": "NON_COMPLIANT", "severity": "P2", "ticket_id": "TCK-1",
           "ticket_duplicate": False, "notified": True, "reason": "LAST_ATTEMPT_FAILED", "summary": "s"}
    with Stubber(sfn) as st:
        st.add_response("start_sync_execution",
                        {"executionArn": "arn:x", "startDate": "2026-11-30", "stopDate": "2026-11-30",
                         "status": "SUCCEEDED", "output": json.dumps(out)},
                        {"stateMachineArn": ANY, "input": ANY})
        res = run_backup_investigation.handler({"resource_id": "fs-gis-prod-01"})
    assert res["ok"] and res["data"]["execution"]["mode"] == "stepfunctions"
    with Stubber(sfn) as st:
        st.add_response("start_sync_execution",
                        {"executionArn": "arn:x", "startDate": "2026-11-30", "stopDate": "2026-11-30",
                         "status": "FAILED", "error": "BackupInvestigationFailed", "cause": "x"},
                        {"stateMachineArn": ANY, "input": ANY})
        res = run_backup_investigation.handler({"resource_id": "fs-gis-prod-01"})
    assert res["error"]["code"] == "UPSTREAM_ERROR"


def test_dispatcher_lambda_mode(aws_env):
    lam = boto3.client("lambda")
    d = ToolDispatcher("lambda", "opscloud-dev", lambda_client=lam)
    with Stubber(lam) as st:
        st.add_response("invoke", {"StatusCode": 200, "Payload": io.BytesIO(b'{"ok": true, "data": {}}')},
                        {"FunctionName": "opscloud-dev-get_inventory", "InvocationType": "RequestResponse",
                         "Payload": ANY})
        env, _ = d.call("get_inventory", {"environment": "QA"})
        assert env["ok"]
        st.add_response("invoke", {"StatusCode": 200, "FunctionError": "Unhandled",
                                   "Payload": io.BytesIO(b'{"errorType": "Runtime.ImportModuleError"}')}, None)
        env, _ = d.call("get_inventory", {})
        assert env["error"]["code"] == "UPSTREAM_ERROR"


def test_bedrock_converse_tool_use(aws_env):
    br = boto3.client("bedrock-runtime")
    p = BedrockProvider("us-east-1", {"small": "model-s", "large": "model-l"}, client=br)
    resp = {"output": {"message": {"role": "assistant", "content": [
        {"text": "Consulto."},
        {"toolUse": {"toolUseId": "tu1", "name": "get_inventory", "input": {"environment": "QA"}}}]}},
        "stopReason": "tool_use", "usage": {"inputTokens": 120, "outputTokens": 15, "totalTokens": 135},
        "metrics": {"latencyMs": 300}}
    with Stubber(br) as st:
        st.add_response("converse", resp, None)
        r = p.chat("small", "sys", [{"role": "user", "content": "hola"}],
                   [ToolSpec("get_inventory", "d", {"type": "object", "properties": {}})])
    assert r.tool_calls[0].name == "get_inventory" and r.usage.input_tokens == 120 and r.model_id == "model-s"
