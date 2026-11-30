"""API HTTP del orquestador (FastAPI). Corre igual en local, en Docker y en Lambda (Web Adapter)."""

from __future__ import annotations

import hmac
import logging
import threading
from collections import Counter
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from orchestrator.app.agent import Agent, build_agent, tool_specs
from orchestrator.app.config import Settings

logging.basicConfig(level=logging.INFO, format="%(message)s")

app = FastAPI(title="OpsCloud Agent", version="0.1.0",
              description="Agente ReAct con tools serverless y cifras verificadas (dataset sintético).")

_settings = Settings.from_env()
_agent: Agent | None = None
_lock = threading.Lock()
STATS: Counter = Counter()


def get_agent() -> Agent:
    global _agent
    with _lock:
        if _agent is None:
            _agent = build_agent(_settings)
    return _agent


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    if _settings.api_key and not (x_api_key and hmac.compare_digest(x_api_key, _settings.api_key)):
        raise HTTPException(status_code=401, detail="API key inválida")


class RunRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    tier: Literal["small", "large"] | None = None


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok", "provider": _settings.provider, "tool_mode": _settings.tool_mode}


@app.get("/v1/tools", dependencies=[Depends(require_api_key)])
def list_tools() -> list[dict]:
    return [{"name": t.name, "description": t.description, "parameters": t.parameters} for t in tool_specs()]


@app.post("/v1/agent/run", dependencies=[Depends(require_api_key)])
def run(req: RunRequest, agent: Agent = Depends(get_agent)) -> dict:
    res = agent.run(req.question, req.tier)
    STATS["runs"] += 1
    STATS["verified"] += int(res.verified)
    STATS["escalated"] += int(res.escalated)
    STATS["tool_calls"] += len(res.tool_calls)
    STATS["tool_errors"] += sum(1 for t in res.tool_calls if not t.ok)
    return res.to_dict()


@app.get("/v1/stats", dependencies=[Depends(require_api_key)])
def stats() -> dict:
    return dict(STATS)
