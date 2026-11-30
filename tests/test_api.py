from fastapi.testclient import TestClient

from orchestrator.app import main
from orchestrator.app.agent import Agent
from orchestrator.app.config import Settings
from orchestrator.app.dispatcher import ToolDispatcher
from orchestrator.app.providers.base import ProviderResponse, ToolCall
from orchestrator.app.providers.mock import ScriptedProvider


def client(script):
    ag = Agent(ScriptedProvider(script), ToolDispatcher("local"), Settings(provider="mock"))
    main.app.dependency_overrides[main.get_agent] = lambda: ag
    return TestClient(main.app)


def test_health_and_tools():
    c = client([])
    assert c.get("/healthz").json()["status"] == "ok"
    assert len(c.get("/v1/tools").json()) == 6


def test_run_endpoint():
    first = ProviderResponse(text="", tool_calls=[ToolCall("1", "get_backup_status", {"only_non_compliant": True})])
    c = client([first,
                ProviderResponse(text="Hay 8 recursos que no cumplen.")])
    r = c.post("/v1/agent/run", json={"question": "¿Cuántos recursos no cumplen su respaldo?"})
    assert r.status_code == 200 and r.json()["verified"] is True
    assert c.get("/v1/stats").json()["runs"] >= 1


def test_input_validation_and_api_key(monkeypatch):
    c = client([])
    assert c.post("/v1/agent/run", json={"question": "x"}).status_code == 422
    monkeypatch.setattr(main._settings, "api_key", "secreto")
    assert c.get("/v1/tools").status_code == 401
    assert c.get("/v1/tools", headers={"X-API-Key": "secreto"}).status_code == 200
