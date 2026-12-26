"""
api_server.py — API HTTP simples (Python puro) para conectar o App Android ao agente.

Endpoints:
  GET  /health            -> status do servidor, modelo, skills e tools
  POST /chat              -> {"message": "..."} -> {"answer": "...", "trace": [...], "memory_count": N}
  POST /memory/clear      -> limpa a memória de curto prazo da sessão
"""

from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer

from agent import StudyAgent
from main import build_model
from skill_loader import SkillLoader
from tools import build_default_registry

AGENT = StudyAgent(
    model=build_model(),
    tools=build_default_registry(),
    skills=SkillLoader(),
)


class AgentHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self._send_json(204, {})

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "model": AGENT.model.name,
                    "skills": [s.name for s in AGENT.skills.list_skills()],
                    "tools": [t.name for t in AGENT.tools.list_tools()],
                    "memory_count": len(AGENT.memory.messages),
                },
            )
            return
        self._send_json(404, {"error": "Endpoint não encontrado"})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body_raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(body_raw)
        except json.JSONDecodeError:
            self._send_json(400, {"error": "JSON inválido"})
            return

        if self.path == "/chat":
            message = str(body.get("message", "")).strip()
            if not message:
                self._send_json(400, {"error": "Campo 'message' obrigatório"})
                return
            result = AGENT.run(message)
            self._send_json(
                200,
                {
                    "answer": result.answer,
                    "trace": result.trace,
                    "memory_count": len(AGENT.memory.messages),
                },
            )
            return

        if self.path == "/memory/clear":
            AGENT.memory.clear()
            self._send_json(200, {"status": "ok", "memory_count": 0})
            return

        self._send_json(404, {"error": "Endpoint não encontrado"})

    def log_message(self, format: str, *args) -> None:
        print(f"[API] {self.address_string()} - {format % args}")


def main() -> None:
    port = int(os.getenv("PORT", "8000"))
    server = HTTPServer(("0.0.0.0", port), AgentHandler)
    print(f"API Meu Agente de Estudos rodando em http://0.0.0.0:{port}")
    print(f"Modelo: {AGENT.model.name} | Skills: {[s.name for s in AGENT.skills.list_skills()]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")


if __name__ == "__main__":
    main()
