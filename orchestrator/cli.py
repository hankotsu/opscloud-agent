"""CLI para probar el agente en proceso.

    python -m orchestrator.cli "¿Qué recursos de PROD no cumplen su política de respaldo?"
    python -m orchestrator.cli --provider bedrock --tier large "Investiga el respaldo de fs-gis-prod-01"
"""

from __future__ import annotations

import argparse
import json
import os


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--provider", choices=["ollama", "bedrock"], default=None)
    ap.add_argument("--tier", choices=["small", "large"], default=None)
    ap.add_argument("--json", action="store_true", help="Imprime el resultado completo en JSON")
    a = ap.parse_args()
    if a.provider:
        os.environ["OPSCLOUD_PROVIDER"] = a.provider

    from orchestrator.app.agent import build_agent

    res = build_agent().run(a.question, a.tier)
    if a.json:
        print(json.dumps(res.to_dict(), indent=2, ensure_ascii=False, default=str))
        return
    print(res.answer)
    print("\n---")
    print(f"tier={res.tier} modelo={res.model_id} verificado={res.verified} escalado={res.escalated} "
          f"pasos={res.steps} latencia_ms={res.latency_ms} tokens={res.usage}")
    for t in res.tool_calls:
        print(f"  [{t.step}] {t.name}({json.dumps(t.arguments, ensure_ascii=False)}) ok={t.ok} "
              f"err={t.error_code} {t.latency_ms}ms{' (cache)' if t.cached else ''}")
    if res.unverified_numbers:
        print(f"  cifras no verificadas: {res.unverified_numbers}")


if __name__ == "__main__":
    main()
