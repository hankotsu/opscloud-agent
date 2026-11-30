import jsonschema
import pytest

from tools import registry
from tools.common.schemas import input_schema
from tools.common.validator import validate

CASES = {
    "get_inventory": [{}, {"environment": "PROD"}, {"environment": "prod"}, {"limit": 0}, {"limit": 101},
                      {"foo": 1}, {"resource_type": "bucket", "missing_tag": "owner_team"}, {"unattached_only": "si"}],
    "get_backup_status": [{}, {"resource_id": "ab"}, {"only_non_compliant": True}, {"limit": 3.5}],
    "get_cost_breakdown": [{}, {"start_date": "2026-11-01", "end_date": "2026-11-30"},
                           {"start_date": "2026-13-01", "end_date": "2026-11-30"},
                           {"start_date": "2026-11-01", "end_date": "2026-11-30", "group_by": "team"},
                           {"start_date": "2026-11-01", "end_date": "2026-11-30", "top_n": 51}],
    "create_ticket": [{"title": "Disco lleno", "description": "Volumen al 95 %", "severity": "P2",
                       "idempotency_key": "abc12345"},
                      {"title": "Disco lleno", "description": "Volumen al 95 %", "severity": "P9",
                       "idempotency_key": "abc12345"},
                      {"title": "Dis", "description": "x", "severity": "P2", "idempotency_key": "a b"}],
    "send_notification": [{"channel": "chat", "recipient_group": "finops", "subject": "Hola", "body": "x",
                           "idempotency_key": "abcdefgh"},
                          {"channel": "sms", "recipient_group": "finops", "subject": "Hola", "body": "x",
                           "idempotency_key": "abcdefgh"}],
    "run_backup_investigation": [{}, {"resource_id": "fs-gis-prod-01"}, {"resource_id": 5}],
}


@pytest.mark.parametrize("tool,doc", [(t, d) for t, docs in CASES.items() for d in docs])
def test_mini_validator_matches_jsonschema(tool, doc):
    schema = input_schema(tool)
    ref = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
    assert (not validate(doc, schema)) == ref.is_valid(doc)


def test_all_schemas_are_valid_jsonschema():
    for name in registry.names():
        jsonschema.Draft202012Validator.check_schema(input_schema(name))


def test_llm_schema_hides_orchestrator_fields():
    p = registry.llm_parameters("create_ticket")
    assert "idempotency_key" not in p["properties"]
    assert "idempotency_key" not in p["required"]
    assert "x-orchestrator-filled" not in p
