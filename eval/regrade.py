"""Recalifica corridas existentes SIN volver a llamar a los modelos.

Para cada respuesta guardada:
  1. re-ejecuta en local (determinístico) las mismas llamadas a tools que hizo el agente,
  2. re-verifica las cifras de la respuesta con el verificador actual,
  3. califica contra las expectativas actuales de eval/tasks.jsonl.

Sirve para corregir falsos positivos del verificador o del calificador de forma transparente:
las respuestas de los modelos no cambian, solo la regla con la que se miden.

Por defecto se ELIMINAN de las salidas re-ejecutadas los campos que las tools ganaron después de la
corrida (V2_FIELDS): así la re-verificación solo usa datos que el modelo realmente pudo ver.

    python eval/regrade.py eval/results/bedrock_small_XXXX.json [otro.json ...]
    python eval/regrade.py --keep-new-fields ...   # (no recomendado) incluye campos agregados después
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Campos agregados a las salidas de las tools después de las corridas v1 (30/11/2026 00:01–00:40).
V2_FIELDS = {"get_backup_status": ["count_by_reason"]}


def strip_new_fields(name: str, env: dict) -> dict:
    data = env.get("data")
    if not isinstance(data, dict) or name not in V2_FIELDS:
        return env
    return {**env, "data": {k: v for k, v in data.items() if k not in V2_FIELDS[name]}}


def regrade_file(path: Path, tasks: dict, keep_new_fields: bool = False) -> dict:
    from eval.run_eval import grade, summarize, to_markdown
    from orchestrator.app import verifier
    from orchestrator.app.dispatcher import ToolDispatcher

    data = json.loads(path.read_text(encoding="utf-8"))
    dispatcher = ToolDispatcher("local")
    rows, changes = [], []
    for row in data["rows"]:
        res = row["result"]
        task = tasks.get(row["id"], row)
        if res["stop_reason"] in {"provider_error", "exception"}:
            new_grade = grade(task, SimpleNamespace(**{**res, "tool_calls": []}))
        else:
            tool_results = []
            for c in res["tool_calls"]:
                env = dispatcher.call(c["name"], c["arguments"])[0]
                tool_results.append(env if keep_new_fields else strip_new_fields(c["name"], env))
            check = verifier.verify(res["answer"], tool_results, res["question"])
            calls = [SimpleNamespace(**c) for c in res["tool_calls"]]
            res = {**res, "verified": check["verified"], "unverified_numbers": check["unverified"]}
            new_grade = grade(task, SimpleNamespace(**{**res, "tool_calls": calls}))
        if new_grade["success"] != row["grade"]["success"]:
            changes.append((row["id"], row["grade"]["success"], new_grade["success"]))
        rows.append({**row, "expected": task["expected"], "result": res, "grade": new_grade})

    meta = {**data["meta"], "regraded_from": path.name, "regraded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "tool_outputs": "con campos nuevos" if keep_new_fields else "sin campos agregados en v2"}
    summary = summarize(rows)
    out = path.with_name(path.stem + "_regrade.json")
    out.write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows}, indent=2, ensure_ascii=False,
                              default=str), encoding="utf-8")
    md = to_markdown(meta, summary, rows).replace(
        "# Resultados de evaluación", "# Resultados de evaluación (RECALIFICADO)", 1)
    md += "\n## Cambios respecto a la calificación original\n\n"
    md += "\n".join(f"- {i}: {'OK' if a else 'FAIL'} → {'OK' if b else 'FAIL'}" for i, a, b in changes) or "Ninguno."
    out.with_suffix(".md").write_text(md + "\n", encoding="utf-8-sig")
    return {"file": path.name, "before": data["summary"]["task_success_rate"],
            "after": summary["task_success_rate"], "verified_before": data["summary"]["verified_rate"],
            "verified_after": summary["verified_rate"], "changes": changes, "out": out.name}


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    keep = "--keep-new-fields" in sys.argv
    if not args:
        sys.exit(__doc__)
    tmp = Path(tempfile.mkdtemp(prefix="opscloud_regrade_"))
    os.environ["OPSCLOUD_LOCAL_STORE"] = str(tmp / "store.json")
    os.environ["OPSCLOUD_LOCAL_OUTBOX"] = str(tmp / "outbox.jsonl")
    for k in ("TICKETS_TABLE", "NOTIFY_TOPIC_ARN", "STATE_MACHINE_ARN"):
        os.environ.pop(k, None)
    tasks = {}
    for line in (ROOT / "eval" / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            t = json.loads(line)
            tasks[t["id"]] = t
    import logging

    logging.getLogger("opscloud.tools").setLevel(logging.WARNING)
    for arg in args:
        r = regrade_file(Path(arg), tasks, keep_new_fields=keep)
        print(f"\n{r['file']}: Task Success {r['before']} % -> {r['after']} % | "
              f"verificadas {r['verified_before']} % -> {r['verified_after']} %  ({r['out']})")
        for i, a, b in r["changes"]:
            print(f"   {i}: {'OK' if a else 'FAIL'} -> {'OK' if b else 'FAIL'}")


if __name__ == "__main__":
    main()
