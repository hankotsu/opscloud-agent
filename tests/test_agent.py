from orchestrator.app import router
from orchestrator.app.agent import Agent
from orchestrator.app.config import Settings
from orchestrator.app.dispatcher import ToolDispatcher, idempotency_key
from orchestrator.app.providers.base import ProviderResponse, ToolCall
from orchestrator.app.providers.bedrock import to_bedrock_messages
from orchestrator.app.providers.mock import ScriptedProvider
from orchestrator.app.providers.ollama import to_ollama_messages


def tc(name, args, i="t1"):
    return ProviderResponse(text="", tool_calls=[ToolCall(i, name, args)])


def agent(script, **kw):
    return Agent(ScriptedProvider(script), ToolDispatcher("local"), Settings(provider="mock", **kw))


def test_react_loop_uses_tool_and_verifies():
    a = agent([tc("get_inventory", {"environment": "PROD", "resource_type": "compute"}),
               ProviderResponse(text="Hay 13 instancias de cómputo en PROD.")])
    r = a.run("¿Cuántas instancias hay en PROD?")
    assert r.verified and r.steps == 2 and r.tier == "small" and not r.escalated
    assert [t.name for t in r.tool_calls] == ["get_inventory"] and r.tool_calls[0].ok


def test_invented_number_triggers_self_correction():
    a = agent([tc("get_inventory", {"environment": "PROD", "resource_type": "compute"}),
               ProviderResponse(text="Hay 15 instancias."),
               ProviderResponse(text="Hay 13 instancias.")])
    r = a.run("¿Cuántas instancias hay en PROD?")
    assert r.verified and r.self_corrected and not r.escalated


def test_escalates_to_large_when_small_fails_verification():
    a = agent([ProviderResponse(text="Cuesta 999 USD."), ProviderResponse(text="Cuesta 888 USD."),
               tc("get_cost_breakdown", {"start_date": "2026-10-01", "end_date": "2026-10-31"}),
               lambda msgs: ProviderResponse(text=f"El total fue USD {msgs[-1]['content']['data']['total_usd']}.")])
    r = a.run("¿Cuánto costó octubre?")
    assert r.escalated and r.tier == "large" and r.verified
    assert [x["tier"] for x in r.attempts] == ["small", "large"]


def test_tool_error_is_returned_to_model_and_counted():
    a = agent([tc("get_inventory", {"resource_id": "vm-erp-prod-1"}),
               ProviderResponse(text="No existe vm-erp-prod-1; quizá te refieres a vm-erp-prod-01.")])
    r = a.run("Estado de vm-erp-prod-1")
    assert r.verified and r.tool_calls[0].error_code == "NOT_FOUND"


def test_unknown_tool_and_max_steps():
    a = agent([tc("borrar_todo", {})] * 3, max_steps=3, escalate_on_failure=False)
    r = a.run("haz algo")
    assert r.stop_reason == "max_steps" and r.tool_calls[0].error_code == "VALIDATION_ERROR"


def test_duplicate_calls_are_cached():
    a = agent([ProviderResponse(text="", tool_calls=[ToolCall("a", "get_inventory", {"environment": "QA"}),
                                                     ToolCall("b", "get_inventory", {"environment": "QA"})]),
               ProviderResponse(text="Listo.")])
    r = a.run("inventario QA")
    assert [t.cached for t in r.tool_calls] == [False, True]


def test_dispatcher_fills_idempotency_key_deterministically():
    d = ToolDispatcher("local")
    p1 = d.prepare("create_ticket", {"title": "abcde", "description": "0123456789", "severity": "P3",
                                     "idempotency_key": "lo-que-invente-el-llm"})
    p2 = d.prepare("create_ticket", {"title": "abcde", "description": "0123456789", "severity": "P3"})
    assert p1["idempotency_key"] == p2["idempotency_key"] == idempotency_key(
        "create_ticket", {"title": "abcde", "description": "0123456789", "severity": "P3"})


def test_router_small_first():
    assert router.choose_tier("¿Cuántas instancias hay en PROD?") == "small"
    assert router.choose_tier("Compara el costo de octubre y noviembre y explica la causa del aumento") == "large"


def test_message_conversion_bedrock_and_ollama():
    call = ToolCall("id1", "get_inventory", {"environment": "QA"})
    msgs = [{"role": "user", "content": "hola"},
            {"role": "assistant", "content": "", "tool_calls": [call]},
            {"role": "tool", "tool_call_id": "id1", "name": "get_inventory", "content": {"ok": False}},
            {"role": "user", "content": "corrige"}]
    b = to_bedrock_messages(msgs)
    assert [m["role"] for m in b] == ["user", "assistant", "user"]
    assert b[2]["content"][0]["toolResult"]["status"] == "error" and b[2]["content"][1] == {"text": "corrige"}
    o = to_ollama_messages("sys", msgs)
    assert o[0]["role"] == "system" and o[2]["tool_calls"][0]["function"]["name"] == "get_inventory"
    assert o[3]["role"] == "tool" and o[3]["tool_name"] == "get_inventory"


def test_provider_failure_on_escalation_keeps_small_answer():
    def boom(_msgs):
        raise RuntimeError("Model use case details have not been submitted")
    a = agent([ProviderResponse(text="Cuesta 999 USD."), ProviderResponse(text="Cuesta 999 USD."), boom])
    r = a.run("¿Cuánto costó octubre?")
    assert not r.escalated and r.tier == "small" and r.stop_reason == "final_answer"
    assert r.attempts[1]["stop_reason"] == "provider_error" and "use case" in r.attempts[1]["error"]


def test_provider_failure_on_forced_tier_returns_controlled_error():
    def boom(_msgs):
        raise RuntimeError("ThrottlingException")
    r = agent([boom]).run("¿Cuántas instancias hay?", tier="large")
    assert r.stop_reason == "provider_error" and not r.verified and "no está disponible" in r.answer
