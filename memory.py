"""
memory.py — Memória de curto prazo (histórico da conversa).

Em aplicações com LLM, o modelo NÃO lembra automaticamente do que foi dito antes.
Por isso, o código guarda uma lista de mensagens (role + content) e envia essa lista
a cada nova pergunta.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ConversationMemory:
    """Guarda o histórico da conversa no formato padrão usado por LLMs."""

    system_prompt: str
    max_messages: int = 20
    messages: list[dict[str, Any]] = field(default_factory=list)

    def add_user(self, content: str) -> None:
        self.messages.append({"role": "user", "content": content})
        self._trim()

    def add_assistant(self, content: str, tool_calls: list[dict[str, Any]] | None = None) -> None:
        msg: dict[str, Any] = {"role": "assistant", "content": content}
        if tool_calls:
            msg["tool_calls"] = tool_calls
        self.messages.append(msg)
        self._trim()

    def add_tool_result(self, tool_name: str, result: Any, tool_call_id: str = "call_1") -> None:
        self.messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "name": tool_name,
                "content": str(result),
            }
        )
        self._trim()

    def build_messages(self, extra_system_context: str = "") -> list[dict[str, Any]]:
        """Monta a lista completa enviada ao modelo (system + histórico)."""
        full_system = self.system_prompt
        if extra_system_context:
            full_system = f"{full_system}\n\n{extra_system_context}"
        return [{"role": "system", "content": full_system}, *self.messages]

    def clear(self) -> None:
        self.messages.clear()

    def _trim(self) -> None:
        """Mantém apenas as mensagens mais recentes para economizar tokens/contexto."""
        if len(self.messages) > self.max_messages:
            self.messages = self.messages[-self.max_messages :]
