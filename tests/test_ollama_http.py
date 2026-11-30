"""Proveedor Ollama contra un servidor HTTP falso (valida el formato real de /api/chat)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from orchestrator.app.agent import Agent
from orchestrator.app.config import Settings
from orchestrator.app.dispatcher import ToolDispatcher
from orchestrator.app.providers.ollama import OllamaProvider


class FakeOllama(BaseHTTPRequestHandler):
    requests: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.requests.append(body)
        if body["messages"][-1]["role"] == "user":
            msg = {"role": "assistant", "content": "", "tool_calls": [
                {"function": {"name": "get_inventory",
                              "arguments": {"environment": "QA", "resource_type": "compute"}}}]}
        else:
            n = json.loads(body["messages"][-1]["content"])["data"]["total_matched"]
            msg = {"role": "assistant", "content": f"En QA hay {n} instancias."}
        out = json.dumps({"message": msg, "prompt_eval_count": 50, "eval_count": 10, "done_reason": "stop"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


def test_agent_with_ollama_http_roundtrip():
    srv = HTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        p = OllamaProvider(f"http://127.0.0.1:{srv.server_port}", {"small": "qwen2.5:3b", "large": "qwen2.5:7b"})
        r = Agent(p, ToolDispatcher("local"), Settings(provider="ollama")).run("¿Cuántas instancias hay en QA?")
    finally:
        srv.shutdown()
    assert r.verified and "6" in r.answer and r.usage == {"input_tokens": 100, "output_tokens": 20}
    first = FakeOllama.requests[0]
    assert first["model"] == "qwen2.5:3b" and first["tools"][0]["type"] == "function"
    assert FakeOllama.requests[1]["messages"][-1]["tool_name"] == "get_inventory"
