import json
from pathlib import Path

from eval.run_eval import grade, summarize
from orchestrator.app.agent import AgentResult, ToolCallRecord

TASKS = Path(__file__).resolve().parents[1] / "eval" / "tasks.jsonl"


def result(answer, calls, verified=True):
    return AgentResult("t", "q", answer, "small", "m", verified, [], False, False, 2, "final_answer", 10.0,
                       {"input_tokens": 1, "output_tokens": 1}, calls)


def test_tasks_file_is_well_formed():
    tasks = [json.loads(line) for line in TASKS.read_text(encoding="utf-8").splitlines()]
    assert len(tasks) >= 30 and len({t["id"] for t in tasks}) == len(tasks)
    assert {t["category"] for t in tasks} >= {"inventario", "respaldos", "costos", "acciones", "workflow", "errores"}


def test_grader_success_and_failure():
    task = {"id": "x", "category": "inventario", "question": "q",
            "expected": {"tools_all": ["get_inventory"], "numbers": [13]}}
    ok = result("Hay 13.", [ToolCallRecord(1, "get_inventory", {}, True, None, 1.0)])
    bad = result("Hay 12.", [ToolCallRecord(1, "get_inventory", {}, True, None, 1.0)])
    assert grade(task, ok)["success"] and not grade(task, bad)["success"]
    s = summarize([{**task, "result": ok.to_dict(), "grade": grade(task, ok)}])
    assert s["task_success_rate"] == 100.0 and s["tool_call_success_rate"] == 100.0


def test_grader_normalizes_accents_case_and_hyphens():
    task = {"id": "c", "category": "costos", "question": "q",
            "expected": {"strings": ["portal-clientes", "facturacion"], "keywords_any": ["cumpl"]}}
    r = result("1. **Portal Clientes** 2. **Facturación** — está cumpliendo", [])
    assert grade(task, r)["success"]


def test_regrade_reverifies_with_local_tools(tmp_path):
    from eval.regrade import regrade_file

    task = {"id": "respaldos-07", "category": "respaldos", "question": "¿Qué recursos no tienen política?",
            "expected": {"tools_all": ["get_backup_status"], "strings": ["bv-datalake-prod-03-boot"]}}
    answer = "| # | Recurso |\n|---|---|\n| 1 | bv-datalake-prod-03-boot |\n| 2 | vol-erp-dev-99-clon |"
    call = ToolCallRecord(1, "get_backup_status", {"only_non_compliant": True}, True, None, 5.0)
    res = result(answer, [call], verified=False)
    row = {**task, "result": res.to_dict(), "grade": {"success": False, "checks": {"verified": False}}}
    f = tmp_path / "run.json"
    f.write_text(json.dumps({"meta": {"provider": "bedrock", "tier": "large", "models": ["m"], "timestamp": "t"},
                             "summary": {"task_success_rate": 0.0, "verified_rate": 0.0}, "rows": [row]}),
                 encoding="utf-8")
    out = regrade_file(f, {task["id"]: task})
    assert out["after"] == 100.0 and out["changes"] == [("respaldos-07", False, True)]


def test_regrade_strips_fields_added_after_the_run(tmp_path):
    from eval.regrade import regrade_file

    task = {"id": "respaldos-07", "category": "respaldos", "question": "¿Cuántos sin política?",
            "expected": {"tools_all": ["get_backup_status"]}}
    call = ToolCallRecord(1, "get_backup_status", {"only_non_compliant": True}, True, None, 5.0)
    res = result("Hay 2 recursos sin política.", [call], verified=False)
    row = {**task, "result": res.to_dict(), "grade": {"success": False, "checks": {"verified": False}}}
    f = tmp_path / "run.json"
    f.write_text(json.dumps({"meta": {"provider": "b", "tier": "small", "models": ["m"], "timestamp": "t"},
                             "summary": {"task_success_rate": 0.0, "verified_rate": 0.0}, "rows": [row]}),
                 encoding="utf-8")
    assert regrade_file(f, {task["id"]: task})["after"] == 0.0          # v1: el "2" no estaba en la salida
    assert regrade_file(f, {task["id"]: task}, keep_new_fields=True)["after"] == 100.0
