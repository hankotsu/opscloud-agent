"""Agente ReAct con tool calling, verificación de cifras, autocorrección y escalamiento small→large."""

from __future__ import annotations

import json
import logging
import time
import uuid
from dataclasses import asdict, dataclass, field

from orchestrator.app import router, verifier
from orchestrator.app.config import Settings
from orchestrator.app.dispatcher import ToolDispatcher
from orchestrator.app.prompts import CORRECTION_PROMPT, system_prompt
from orchestrator.app.providers.base import ToolSpec, Usage
from tools import registry
from tools.common import dataset

log = logging.getLogger("opscloud.agent")


@dataclass
class ToolCallRecord:
    step: int
    name: str
    arguments: dict
    ok: bool
    error_code: str | None
    latency_ms: float
    cached: bool = False


@dataclass
class AgentResult:
    trace_id: str
    question: str
    answer: str
    tier: str
    model_id: str | None
    verified: bool
    unverified_numbers: list[str]
    escalated: bool
    self_corrected: bool
    steps: int
    stop_reason: str
    latency_ms: float
    usage: dict
    tool_calls: list[ToolCallRecord] = field(default_factory=list)
    attempts: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def tool_specs() -> list[ToolSpec]:
    return [ToolSpec(n, registry.TOOLS[n].description, registry.llm_parameters(n)) for n in registry.names()]


class Agent:
    def __init__(self, provider, dispatcher: ToolDispatcher, settings: Settings | None = None):
        self.provider = provider
        self.dispatcher = dispatcher
        self.settings = settings or Settings()
        self.specs = tool_specs()
        self.system = system_prompt(dataset.metadata())

    def _loop(self, question: str, tier: str, trace_id: str) -> dict:
        messages: list[dict] = [{"role": "user", "content": question}]
        usage = Usage()
        records: list[ToolCallRecord] = []
        results: list[dict] = []
        cache: dict[str, dict] = {}
        corrected = False
        model_id = self.provider.model_id(tier)
        for step in range(1, self.settings.max_steps + 1):
            resp = self.provider.chat(tier, self.system, messages, self.specs)
            usage.add(resp.usage)
            model_id = resp.model_id or model_id
            if resp.tool_calls:
                messages.append({"role": "assistant", "content": resp.text, "tool_calls": resp.tool_calls})
                for tc in resp.tool_calls:
                    key = json.dumps([tc.name, tc.arguments], sort_keys=True, ensure_ascii=False)
                    cached = key in cache
                    if cached:
                        env, ms = cache[key], 0.0
                    else:
                        env, ms = self.dispatcher.call(tc.name, tc.arguments)
                        cache[key] = env
                    results.append(env)
                    err = (env.get("error") or {}).get("code")
                    records.append(ToolCallRecord(step, tc.name, tc.arguments, bool(env.get("ok")), err, ms, cached))
                    log.info(json.dumps({"event": "agent_tool_call", "trace_id": trace_id, "step": step,
                                         "tool": tc.name, "ok": env.get("ok"), "error_code": err,
                                         "latency_ms": ms, "cached": cached}))
                    messages.append({"role": "tool", "tool_call_id": tc.id, "name": tc.name, "content": env})
                continue
            answer = resp.text.strip()
            check = verifier.verify(answer, results, question)
            if not check["verified"] and self.settings.self_correct and not corrected:
                corrected = True
                messages.append({"role": "assistant", "content": answer})
                fix = CORRECTION_PROMPT.format(nums=", ".join(check["unverified"]))
                messages.append({"role": "user", "content": fix})
                continue
            return {"answer": answer, "verified": check["verified"], "unverified": check["unverified"],
                    "steps": step, "stop_reason": "final_answer", "usage": usage, "records": records,
                    "self_corrected": corrected, "model_id": model_id}
        return {"answer": "No pude completar la tarea dentro del límite de pasos. Intenta acotar la consulta.",
                "verified": False, "unverified": [], "steps": self.settings.max_steps, "stop_reason": "max_steps",
                "usage": usage, "records": records, "self_corrected": corrected, "model_id": model_id}

    def _safe_loop(self, question: str, tier: str, trace_id: str) -> dict:
        """Ejecuta el ciclo ReAct; un error del proveedor LLM no tumba al agente."""
        try:
            return self._loop(question, tier, trace_id)
        except Exception as e:  # noqa: BLE001 - frontera con el proveedor (throttling, acceso, red)
            err = f"{type(e).__name__}: {str(e)[:300]}"
            log.warning(json.dumps({"event": "provider_error", "trace_id": trace_id, "tier": tier, "error": err}))
            return {"answer": "No pude completar la consulta: el modelo de lenguaje no está disponible en este "
                              "momento. Intenta nuevamente en unos minutos.",
                    "verified": False, "unverified": [], "steps": 0, "stop_reason": "provider_error",
                    "usage": Usage(), "records": [], "self_corrected": False,
                    "model_id": self.provider.model_id(tier), "error": err}

    def run(self, question: str, tier: str | None = None) -> AgentResult:
        trace_id = uuid.uuid4().hex
        started = time.perf_counter()
        first_tier = tier or router.choose_tier(question)
        attempts = []
        out = self._safe_loop(question, first_tier, trace_id)
        attempts.append({"tier": first_tier, "verified": out["verified"], "stop_reason": out["stop_reason"],
                         **({"error": out["error"]} if "error" in out else {})})
        final_tier, escalated = first_tier, False
        total_usage = Usage()
        total_usage.add(out["usage"])
        all_records = list(out["records"])
        ok = out["verified"] and out["stop_reason"] == "final_answer"
        if not ok and first_tier == "small" and self.settings.escalate_on_failure and tier is None:
            out2 = self._safe_loop(question, "large", trace_id)
            attempts.append({"tier": "large", "verified": out2["verified"], "stop_reason": out2["stop_reason"],
                             **({"error": out2["error"]} if "error" in out2 else {})})
            total_usage.add(out2["usage"])
            all_records.extend(out2["records"])
            # Si el tier large falla por el proveedor, se conserva la mejor respuesta disponible (la del small).
            if out2["stop_reason"] != "provider_error" or out["stop_reason"] == "provider_error":
                out, final_tier, escalated = out2, "large", True
        result = AgentResult(
            trace_id=trace_id, question=question, answer=out["answer"], tier=final_tier,
            model_id=out["model_id"], verified=out["verified"], unverified_numbers=out["unverified"],
            escalated=escalated, self_corrected=out["self_corrected"], steps=out["steps"],
            stop_reason=out["stop_reason"], latency_ms=round((time.perf_counter() - started) * 1000, 1),
            usage={"input_tokens": total_usage.input_tokens, "output_tokens": total_usage.output_tokens},
            tool_calls=all_records, attempts=attempts,
        )
        log.info(json.dumps({"event": "agent_run", "trace_id": trace_id, "tier": final_tier,
                             "escalated": escalated, "verified": result.verified, "steps": result.steps,
                             "stop_reason": result.stop_reason, "tool_calls": len(all_records),
                             "latency_ms": result.latency_ms, **result.usage}))
        return result


def build_agent(settings: Settings | None = None, provider=None) -> Agent:
    from orchestrator.app.providers import build_provider

    settings = settings or Settings.from_env()
    provider = provider or build_provider(settings)
    dispatcher = ToolDispatcher(settings.tool_mode, settings.tool_prefix, region=settings.aws_region)
    return Agent(provider, dispatcher, settings)
