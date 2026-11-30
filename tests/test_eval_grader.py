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
