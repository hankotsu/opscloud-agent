import json
from pathlib import Path

from tools import registry

ASL = Path(__file__).resolve().parents[1] / "workflow" / "backup_investigation.asl.json.tftpl"


def render() -> dict:
    text = ASL.read_text(encoding="utf-8")
    for k in ("fn_get_backup_status", "fn_get_inventory", "fn_create_ticket", "fn_send_notification"):
        text = text.replace("${" + k + "}", f"arn:aws:lambda:us-east-1:111111111111:function:x-{k}")
    assert "${" not in text
    return json.loads(text)


def test_asl_structure_is_consistent():
    asl = render()
    states = asl["States"]
    assert asl["StartAt"] in states
    for name, st in states.items():
        for ref in [st.get("Next"), st.get("Default"), *[c["Next"] for c in st.get("Choices", [])],
                    *[c["Next"] for c in st.get("Catch", [])]]:
            assert ref is None or ref in states, f"{name} -> {ref}"
        if st["Type"] == "Task":
            assert st.get("Retry") and st.get("Catch"), f"{name} sin Retry/Catch"
        assert st["Type"] in {"Task", "Choice", "Pass", "Fail", "Succeed"}
        if st["Type"] not in {"Choice", "Fail", "Succeed"}:
            assert st.get("End") or st.get("Next"), name


def run(rid):
    res = registry.handler("run_backup_investigation")({"resource_id": rid}, None)
    assert res["ok"], res
    return res["data"]


def test_non_compliant_prod_creates_p2_ticket_and_notifies():
    d = run("fs-gis-prod-01")
    assert d["finding"] == "NON_COMPLIANT" and d["severity"] == "P2" and d["notified"] is True
    assert d["ticket_id"].startswith("TCK-") and d["execution"]["mode"] == "local"


def test_non_compliant_qa_is_p3():
    assert run("db-erp-qa-01")["severity"] == "P3"


def test_compliant_creates_nothing():
    d = run("db-erp-prod-01")
    assert d["finding"] == "COMPLIANT" and d["ticket_id"] is None


def test_workflow_is_idempotent():
    a, b = run("db-portal-clientes-prod-01"), run("db-portal-clientes-prod-01")
    assert a["ticket_id"] == b["ticket_id"] and b["ticket_duplicate"] is True


def test_not_found_and_not_applicable():
    assert run("srv-inexistente-99")["finding"] == "NOT_FOUND"
    assert run("bkt-gis-prod-docs")["finding"] == "NOT_APPLICABLE"
