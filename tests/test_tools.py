import json

import jsonschema

from tools import registry
from tools.common import dataset
from tools.common.schemas import load, output_schema

ENVELOPE = load("envelope")


def call(name, args):
    res = registry.handler(name)(args, None)
    jsonschema.validate(res, ENVELOPE)
    if res["ok"]:
        jsonschema.validate(res["data"], output_schema(name))
    return res


def test_inventory_counts_match_dataset():
    expected = sum(1 for r in dataset.inventory() if r["environment"] == "PROD" and r["type"] == "compute")
    res = call("get_inventory", {"environment": "PROD", "resource_type": "compute", "limit": 2})
    assert res["ok"] and res["data"]["total_matched"] == expected
    assert res["data"]["returned"] == 2 and res["data"]["truncated"] is True


def test_inventory_not_found_suggests_similar_ids():
    res = call("get_inventory", {"resource_id": "vm-erp-prod-1"})
    assert res["error"]["code"] == "NOT_FOUND"
    assert "vm-erp-prod-01" in res["error"]["details"]["similar_ids"]


def test_inventory_missing_tag_and_unattached():
    res = call("get_inventory", {"missing_tag": "owner_team"})
    ids = {i["resource_id"] for i in res["data"]["items"]}
    assert ids == {"vm-datalake-prod-03", "bv-datalake-prod-03-boot"}
    res = call("get_inventory", {"unattached_only": True})
    assert [i["resource_id"] for i in res["data"]["items"]] == ["vol-erp-dev-99-clon"]


def test_validation_error_envelope():
    res = call("get_inventory", {"environment": "prod"})
    assert res["ok"] is False and res["error"]["code"] == "VALIDATION_ERROR" and res["error"]["retryable"] is False


def test_backup_compliance_rules():
    res = call("get_backup_status", {"only_non_compliant": True})
    reasons = {i["resource_id"]: i["reason"] for i in res["data"]["items"]}
    assert reasons["vol-erp-dev-99-clon"] == "NO_POLICY"
    assert reasons["bv-mesa-ayuda-dev-01-boot"] == "NEVER_SUCCEEDED"
    assert reasons["fs-gis-prod-01"] == "LAST_ATTEMPT_FAILED"
    assert reasons["db-portal-clientes-prod-01"] == "RPO_EXCEEDED"
    assert res["data"]["non_compliant_count"] == len(reasons) == 8
    ok = call("get_backup_status", {"resource_id": "db-erp-prod-01"})["data"]["items"][0]
    assert ok["compliant"] and ok["hours_since_last_success"] <= ok["rpo_hours"]


def test_backup_not_applicable_for_compute_and_bucket():
    vm = call("get_backup_status", {"resource_id": "vm-erp-prod-01"})
    assert vm["error"]["code"] == "NOT_APPLICABLE"
    assert "bv-erp-prod-01-boot" in vm["error"]["details"]["related_resources"]
    assert call("get_backup_status", {"resource_id": "bkt-gis-prod-docs"})["error"]["code"] == "NOT_APPLICABLE"


def test_cost_total_matches_independent_sum():
    rows = [r for r in dataset.costs() if "2026-10-01" <= r["date"] <= "2026-10-31"]
    expected = round(sum(r["cost_usd"] for r in rows), 2)
    res = call("get_cost_breakdown", {"start_date": "2026-10-01", "end_date": "2026-10-31"})
    assert res["data"]["total_usd"] == expected
    assert abs(sum(r["pct_of_total"] for r in res["data"]["rows"]) - 100) < 0.5


def test_cost_compare_previous_period_and_filters():
    res = call("get_cost_breakdown", {"start_date": "2026-11-21", "end_date": "2026-11-30",
                                      "service": "File Storage", "compare_previous_period": True})
    d = res["data"]
    assert d["delta_pct"] > 10  # anomalía inyectada en fs-gis-prod-01
    assert d["previous_total_usd"] is not None and d["delta_usd"] > 0


def test_cost_errors():
    assert call("get_cost_breakdown", {"start_date": "2025-01-01", "end_date": "2025-01-31"})["error"]["code"] \
        == "OUT_OF_RANGE"
    assert call("get_cost_breakdown", {"start_date": "2026-11-30", "end_date": "2026-11-01"})["error"]["code"] \
        == "VALIDATION_ERROR"
    warn = call("get_cost_breakdown", {"start_date": "2026-09-01", "end_date": "2026-09-30",
                                       "compare_previous_period": True})
    assert warn["ok"] and warn["data"]["warnings"] and warn["data"]["delta_pct"] is None


def test_create_ticket_idempotent_and_conflict():
    args = {"title": "Respaldo fallido", "description": "Snapshot con timeout", "severity": "P2",
            "resource_id": "fs-gis-prod-01", "idempotency_key": "test-key-0001"}
    a = call("create_ticket", args)
    b = call("create_ticket", args)
    assert a["data"]["created"] and not a["data"]["duplicate"]
    assert b["data"]["duplicate"] and b["data"]["ticket_id"] == a["data"]["ticket_id"]
    c = call("create_ticket", {**args, "severity": "P1"})
    assert c["error"]["code"] == "CONFLICT"


def test_create_ticket_unknown_resource():
    res = call("create_ticket", {"title": "Algo raro", "description": "Descripción larga", "severity": "P4",
                                 "resource_id": "no-existe-01", "idempotency_key": "test-key-0002"})
    assert res["error"]["code"] == "NOT_FOUND"


def test_send_notification_idempotent(isolated_store):
    args = {"channel": "chat", "recipient_group": "finops", "subject": "Alerta", "body": "File Storage crece",
            "idempotency_key": "notif-key-0001"}
    a = call("send_notification", args)
    b = call("send_notification", args)
    assert not a["data"]["duplicate"] and b["data"]["duplicate"]
    lines = (isolated_store / "outbox.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["recipient_group"] == "finops"


def test_string_event_is_accepted():
    res = registry.handler("get_inventory")(json.dumps({"environment": "QA"}), None)
    assert res["ok"]


def test_unhandled_exception_maps_to_internal(monkeypatch):
    from tools.handlers import get_inventory

    def boom():
        raise RuntimeError("x")

    monkeypatch.setattr(get_inventory.dataset, "inventory", boom)
    res = get_inventory.handler({"environment": "PROD"})
    assert res["error"]["code"] == "INTERNAL" and res["error"]["retryable"] is True


def test_backup_count_by_reason():
    d = call("get_backup_status", {"only_non_compliant": True})["data"]
    assert d["count_by_reason"]["NO_POLICY"] == 2 and sum(d["count_by_reason"].values()) == d["total_matched"]
