"""Ejecuta el set de evaluación y calcula los KPIs del Proyecto 3.

    python eval/run_eval.py --provider ollama --tier small --out eval/results/ollama_small.json
    python eval/run_eval.py --provider bedrock               # router small-first con escalamiento
    python eval/run_eval.py --provider bedrock --tier large --only costos,errores

KPIs (definiciones en docs/03_kpis_y_evaluacion.md):
  task_success_rate, tool_call_success_rate, error_handling_rate, verified_rate,
  escalation_rate, latency p50/p95, avg_steps, avg_tool_calls, tokens promedio.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

MALFORMED = {"VALIDATION_ERROR", "INTERNAL", "UPSTREAM_ERROR"}


def _norm(s: str) -> str:
    """Normaliza para comparar texto: minúsculas, sin tildes, guiones/guiones bajos como espacio."""
    import unicodedata

    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.replace("-", " ").replace("_", " ").split())


def grade(task: dict, res) -> dict:
    from orchestrator.app import verifier

    exp = task["expected"]
    called = [t.name for t in res.tool_calls]
    ans = _norm(res.answer)
    checks = {"verified": res.verified, "finished": res.stop_reason == "final_answer"}
    if exp.get("tools_all"):
        checks["tools"] = all(t in called for t in exp["tools_all"])
    if exp.get("numbers"):
        checks["numbers"] = all(verifier.contains_number(res.answer, n) for n in exp["numbers"])
    if exp.get("strings"):
        checks["strings"] = all(_norm(s) in ans for s in exp["strings"])
    if exp.get("keywords_any"):
        checks["keywords"] = any(_norm(k) in ans for k in exp["keywords_any"])
    if exp.get("error_codes_any"):
        checks["error_seen"] = any(t.error_code in exp["error_codes_any"] for t in res.tool_calls)
    return {"success": all(checks.values()), "checks": checks}


def pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    k = (len(v) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(v) - 1)
    return round(v[lo] + (v[hi] - v[lo]) * (k - lo), 1)


def summarize(rows: list[dict]) -> dict:
    n = len(rows)
    calls = [c for r in rows for c in r["result"]["tool_calls"]]
    good_calls = [c for c in calls if c["error_code"] not in MALFORMED]
    err_rows = [r for r in rows if r["category"] == "errores"]
    lat = [r["result"]["latency_ms"] for r in rows]
    by_cat: dict[str, list[bool]] = {}
    for r in rows:
        by_cat.setdefault(r["category"], []).append(r["grade"]["success"])
    tool_lat: dict[str, list[float]] = {}
    for c in calls:
        if not c["cached"]:
            tool_lat.setdefault(c["name"], []).append(c["latency_ms"])
    return {
        "tasks": n,
        "task_success_rate": round(sum(r["grade"]["success"] for r in rows) / n * 100, 1) if n else 0,
        "tool_call_success_rate": round(len(good_calls) / len(calls) * 100, 1) if calls else None,
        "error_handling_rate": round(sum(r["grade"]["success"] for r in err_rows) / len(err_rows) * 100, 1)
        if err_rows else None,
        "verified_rate": round(sum(r["result"]["verified"] for r in rows) / n * 100, 1) if n else 0,
        "provider_errors": sum(1 for r in rows if r["result"]["stop_reason"] in {"provider_error", "exception"}),
        "escalation_rate": round(sum(r["result"]["escalated"] for r in rows) / n * 100, 1) if n else 0,
        "self_correction_rate": round(sum(r["result"]["self_corrected"] for r in rows) / n * 100, 1) if n else 0,
        "latency_ms": {"p50": pct(lat, 0.5), "p95": pct(lat, 0.95), "max": max(lat) if lat else 0},
        "avg_steps": round(statistics.mean(r["result"]["steps"] for r in rows), 2) if n else 0,
        "avg_tool_calls": round(len(calls) / n, 2) if n else 0,
        "avg_input_tokens": round(statistics.mean(r["result"]["usage"]["input_tokens"] for r in rows)) if n else 0,
        "avg_output_tokens": round(statistics.mean(r["result"]["usage"]["output_tokens"] for r in rows)) if n else 0,
        "success_by_category": {k: f"{sum(v)}/{len(v)}" for k, v in by_cat.items()},
        "tool_latency_ms_p50": {k: pct(v, 0.5) for k, v in tool_lat.items()},
    }


def to_markdown(meta: dict, s: dict, rows: list[dict]) -> str:
    lines = [
        f"# Resultados de evaluación — {meta['provider']} / tier={meta['tier']}",
        "",
        f"Fecha: {meta['timestamp']} · Tareas: {s['tasks']} · Modelos: {', '.join(meta['models'])}",
        "",
        "| KPI | Valor |",
        "|---|---|",
        f"| Task Success Rate | {s['task_success_rate']} % |",
        f"| Tool-Call Success Rate | {s['tool_call_success_rate']} % |",
        f"| Error Handling Rate | {s['error_handling_rate']} % |",
        f"| Respuestas con cifras verificadas | {s['verified_rate']} % |",
        f"| Escalamiento small→large | {s['escalation_rate']} % |",
        f"| Errores del proveedor LLM (controlados) | {s['provider_errors']} |",
        f"| Latencia de resolución p50 / p95 | {s['latency_ms']['p50']} / {s['latency_ms']['p95']} ms |",
        f"| Pasos promedio por tarea | {s['avg_steps']} |",
        f"| Tool calls promedio por tarea | {s['avg_tool_calls']} |",
        f"| Tokens promedio entrada / salida | {s['avg_input_tokens']} / {s['avg_output_tokens']} |",
        "",
        "## Éxito por categoría",
        "",
        "| Categoría | Éxito |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in s["success_by_category"].items()],
        "",
        "## Tareas fallidas",
        "",
    ]
    failed = [r for r in rows if not r["grade"]["success"]]
    if not failed:
        lines.append("Ninguna.")
    for r in failed:
        bad = [k for k, v in r["grade"]["checks"].items() if not v]
        lines.append(f"- **{r['id']}** ({', '.join(bad)}): {r['question']}")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", choices=["ollama", "bedrock"], required=True)
    ap.add_argument("--tier", choices=["small", "large", "router"], default="router")
    ap.add_argument("--tasks", default=str(ROOT / "eval" / "tasks.jsonl"))
    ap.add_argument("--only", default="", help="Categorías separadas por coma")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="")
    a = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="opscloud_eval_"))
    os.environ["OPSCLOUD_PROVIDER"] = a.provider
    os.environ.setdefault("OPSCLOUD_LOCAL_STORE", str(tmp / "store.json"))
    os.environ.setdefault("OPSCLOUD_LOCAL_OUTBOX", str(tmp / "outbox.jsonl"))

    from orchestrator.app.agent import build_agent

    agent = build_agent()
    tasks = [json.loads(line) for line in open(a.tasks, encoding="utf-8") if line.strip()]
    if a.only:
        cats = set(a.only.split(","))
        tasks = [t for t in tasks if t["category"] in cats]
    if a.limit:
        tasks = tasks[: a.limit]

    rows, models = [], set()
    for i, t in enumerate(tasks, 1):
        try:
            res = agent.run(t["question"], None if a.tier == "router" else a.tier)
        except Exception as e:  # noqa: BLE001 - una tarea fallida no detiene el eval
            from orchestrator.app.agent import AgentResult
            res = AgentResult("error", t["question"], f"ERROR: {type(e).__name__}: {e}", a.tier, None, False, [],
                              False, False, 0, "exception", 0.0, {"input_tokens": 0, "output_tokens": 0}, [])
        g = grade(t, res)
        models.add(res.model_id or "?")
        rows.append({**t, "result": res.to_dict(), "grade": g})
        print(f"[{i:02d}/{len(tasks)}] {'OK ' if g['success'] else 'FAIL'} {t['id']:<14} "
              f"{res.latency_ms:>8.0f} ms  tier={res.tier}  {'' if g['success'] else g['checks']}")

    meta = {"provider": a.provider, "tier": a.tier, "models": sorted(models),
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")}
    s = summarize(rows)
    print(json.dumps(s, indent=2, ensure_ascii=False))
    out = Path(a.out or ROOT / "eval" / "results" / f"{a.provider}_{a.tier}_{time.strftime('%Y%m%d_%H%M%S')}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"meta": meta, "summary": s, "rows": rows}, indent=2, ensure_ascii=False,
                              default=str), encoding="utf-8")
    out.with_suffix(".md").write_text(to_markdown(meta, s, rows), encoding="utf-8-sig")
    print(f"\nResultados: {out}\nResumen:    {out.with_suffix('.md')}")


if __name__ == "__main__":
    main()
