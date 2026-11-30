"""Modelo de costos a partir de resultados reales del eval (tokens y latencias medidos).

    cp scripts/pricing.example.json scripts/pricing.json   # completar precios oficiales
    python scripts/cost_model.py eval/results/bedrock_router_XXXX.json --pricing scripts/pricing.json

Calcula: costo por 1k tokens efectivo, costo LLM por tarea, costo serverless por tarea
(Lambda orquestador + Lambdas de tools + Step Functions Express) y proyección mensual.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter


def need(v, label):
    if v is None:
        sys.exit(f"Falta el precio '{label}' en el archivo de precios. Complétalo desde la página oficial.")
    return v


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--pricing", default="scripts/pricing.json")
    a = ap.parse_args()
    res = json.load(open(a.results, encoding="utf-8"))
    p = json.load(open(a.pricing, encoding="utf-8"))
    asm = p["assumptions"]
    rows = res["rows"]
    n = len(rows)

    llm_cost = 0.0
    tokens_in = tokens_out = 0
    for r in rows:
        mid = r["result"]["model_id"]
        price = p["models"].get(mid)
        if price is None:
            sys.exit(f"Modelo sin precio en {a.pricing}: {mid}")
        u = r["result"]["usage"]
        tokens_in += u["input_tokens"]
        tokens_out += u["output_tokens"]
        llm_cost += u["input_tokens"] / 1000 * need(price["input_per_1k_tokens"], f"{mid}.input") \
            + u["output_tokens"] / 1000 * need(price["output_per_1k_tokens"], f"{mid}.output")

    calls = Counter(c["name"] for r in rows for c in r["result"]["tool_calls"] if not c["cached"])
    total_calls = sum(calls.values())
    wf = calls.get("run_backup_investigation", 0)
    lam = p["lambda"]
    req_price = need(lam["per_1m_requests"], "lambda.per_1m_requests") / 1e6
    gbs_arm = need(lam["per_gb_second_arm64"], "lambda.per_gb_second_arm64")
    gbs_x86 = need(lam["per_gb_second_x86"], "lambda.per_gb_second_x86")
    orch_s = sum(r["result"]["latency_ms"] for r in rows) / 1000
    # Cada workflow invoca hasta 4 Lambdas internas (backup, inventario, ticket, notificación)
    tool_invocations = total_calls + wf * 4
    lambda_cost = (n + tool_invocations) * req_price \
        + orch_s * asm["orchestrator_memory_gb"] * gbs_x86 \
        + tool_invocations * asm["tool_lambda_avg_duration_s"] * asm["tool_lambda_memory_gb"] * gbs_arm
    sfn = p["stepfunctions_express"]
    sfn_cost = wf * need(sfn["per_1m_requests"], "stepfunctions_express.per_1m_requests") / 1e6 \
        + wf * asm["workflow_avg_duration_s"] * asm["workflow_memory_gb"] * need(sfn["per_gb_second"],
                                                                                  "stepfunctions_express.per_gb_second")
    total = llm_cost + lambda_cost + sfn_cost
    per_task = total / n
    out = {
        "tasks": n,
        "tokens": {"input": tokens_in, "output": tokens_out},
        "llm_cost_usd": round(llm_cost, 6),
        "lambda_cost_usd": round(lambda_cost, 6),
        "stepfunctions_cost_usd": round(sfn_cost, 6),
        "total_cost_usd": round(total, 6),
        "cost_per_task_usd": round(per_task, 6),
        "effective_cost_per_1k_tokens_usd": round(llm_cost / ((tokens_in + tokens_out) / 1000), 6)
        if tokens_in + tokens_out else None,
        "cost_per_1k_tasks_usd": round(per_task * 1000, 4),
        "monthly_projection_usd": round(per_task * asm["monthly_tasks"], 2),
        "llm_share_pct": round(llm_cost / total * 100, 1) if total else None,
        "tool_calls_by_tool": dict(calls),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
