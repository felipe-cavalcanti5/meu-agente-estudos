"""
models.py — Camada de Modelo (LLM).

O "Modelo" é o cérebro que lê a lista de mensagens (system + histórico) e responde:
- Ou com uma resposta em texto para o usuário,
- Ou com um pedido para chamar uma ferramenta (tool_call).

Aqui temos duas implementações da mesma interface `LLMModel`:
1. `MockStudyLLM`: simulado, grátis e offline, ótimo para aprender o fluxo sem chave de API.
2. `OpenAICompatibleLLM`: cliente HTTP real (stdlib) que funciona com OpenAI, Gemini ou Ollama.
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    name: str
    arguments: dict[str, Any]
    id: str = "call_1"


@dataclass
class ModelResponse:
    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMModel(Protocol):
    name: str

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        ...


class MockStudyLLM:
    """Modelo simulado para aprender o loop de agentes sem API paga."""

    def __init__(self, name: str = "mock-estudos-v1") -> None:
        self.name = name

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        if not messages:
            return ModelResponse(content="Olá! Como posso ajudar nos seus estudos hoje?")

        system_text = next(
            (m["content"] for m in messages if m.get("role") == "system"),
            "",
        )
        last = messages[-1]

        # Se a última mensagem é o retorno de uma ferramenta, o modelo lê esse
        # resultado e formula uma resposta final amigável para o usuário.
        if last.get("role") == "tool":
            tool_name = last.get("name", "ferramenta")
            tool_output = last.get("content", "")
            return ModelResponse(
                content=f"Pronto! Usei a ferramenta `{tool_name}` e aqui está o resultado:\n\n{tool_output}"
            )

        user_text = str(last.get("content", "")).strip()
        lower = user_text.lower()

        # 1) Intenção: listar anotações (chama tool)
        if any(p in lower for p in ("listar", "minhas anota", "ver anota", "quais notas", "ver notas")):
            return ModelResponse(
                tool_calls=[ToolCall(name="listar_anotacoes", arguments={})]
            )

        # 2) Intenção: buscar anotação (chama tool)
        if any(p in lower for p in ("buscar ", "procurar ", "pesquisar ")):
            termo = re.sub(r"^(buscar|procurar|pesquisar)\s+", "", user_text, flags=re.IGNORECASE)
            termo = re.sub(r"^(anota[cç][õo]es\s+)?(sobre|por)\s+", "", termo, flags=re.IGNORECASE).strip()
            return ModelResponse(
                tool_calls=[ToolCall(name="buscar_anotacao", arguments={"termo": termo or "estudo"})]
            )

        # 3) Intenção: salvar anotação (chama tool)
        if any(p in lower for p in ("salva", "anota", "lembra")):
            titulo, conteudo = self._parse_note(user_text)
            return ModelResponse(
                tool_calls=[
                    ToolCall(
                        name="salvar_anotacao",
                        arguments={"titulo": titulo, "conteudo": conteudo},
                    )
                ]
            )

        # 4) Intenção: calcular plano de estudo (chama tool)
        if any(p in lower for p in ("plano", "pomodoro", "horas", "cronograma")):
            horas, dias = self._parse_study_plan(lower)
            if horas and dias:
                return ModelResponse(
                    tool_calls=[
                        ToolCall(
                            name="calcular_plano_estudo",
                            arguments={"horas_por_dia": horas, "dias": dias},
                        )
                    ]
                )

        # 5) Skill ativa: Quiz
        if "Skill: Quiz de Fixação" in system_text:
            tema = self._extract_topic(user_text, default="LLMs e Agentes")
            return ModelResponse(content=self._build_quiz(tema))

        # 6) Skill ativa: Resumo
        if "Skill: Resumo Didático" in system_text:
            tema = self._extract_topic(user_text, default="Agentes de IA")
            return ModelResponse(content=self._build_summary(tema))

        # 7) Resposta geral (mostra também uso da memória de curto prazo)
        user_turns = sum(1 for m in messages if m.get("role") == "user")
        return ModelResponse(
            content=(
                f"Recebi sua mensagem (turno #{user_turns} nesta memória de conversa): "
                f"\"{user_text}\".\n\n"
                "Experimente pedir:\n"
                "- \"Resumo sobre agentes de IA\" (ativa a skill `resumo`)\n"
                "- \"Gere um quiz sobre LLMs\" (ativa a skill `quiz`)\n"
                "- \"Salve uma anotação: Título | Conteúdo\" (usa a tool `salvar_anotacao`)\n"
                "- \"Listar minhas anotações\" (usa a tool `listar_anotacoes`)\n"
                "- \"Monte um plano de 2 horas por 5 dias\" (usa a tool `calcular_plano_estudo`)"
            )
        )

    @staticmethod
    def _parse_note(text: str) -> tuple[str, str]:
        # Aceita formato "Salve uma anotação: Título | Conteúdo"
        after_colon = text.split(":", 1)[1].strip() if ":" in text else text
        if "|" in after_colon:
            titulo, conteudo = after_colon.split("|", 1)
            return titulo.strip() or "Estudo", conteudo.strip() or after_colon
        cleaned = re.sub(
            r"^(salve|salvar|anote|anotar|lembre)\s+(uma\s+anota[cç][aã]o\s+)?(sobre\s+)?",
            "",
            after_colon,
            flags=re.IGNORECASE,
        ).strip()
        palavras = cleaned.split()
        titulo = " ".join(palavras[:3]).capitalize() if palavras else "Anotação"
        return titulo, cleaned or text

    @staticmethod
    def _parse_study_plan(lower: str) -> tuple[float | None, int | None]:
        horas_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:h|hora|horas)", lower)
        dias_match = re.search(r"(\d+)\s*(?:d|dia|dias)", lower)
        horas = float(horas_match.group(1).replace(",", ".")) if horas_match else None
        dias = int(dias_match.group(1)) if dias_match else None
        return horas, dias

    @staticmethod
    def _extract_topic(text: str, default: str) -> str:
        match = re.search(r"(?:sobre|de|da|do)\s+(.+)$", text, flags=re.IGNORECASE)
        if match:
            return match.group(1).strip(" ?!.")
        return default

    @staticmethod
    def _build_summary(tema: str) -> str:
        return (
            f"**Em resumo (TL;DR):** `{tema}` pode ser entendido de forma simples "
            "dividindo o assunto em entrada, processamento e resultado prático.\n\n"
            "**3 pontos-chave:**\n"
            f"1. **Base:** todo conceito em `{tema}` resolve um problema específico de forma organizada.\n"
            "2. **Fluxo:** em projetos com LLM, o modelo pensa no próximo passo, skills ensinam *como* agir e tools executam ações reais.\n"
            "3. **Prática:** testar com exemplos pequenos ajuda a fixar muito mais rápido do que só ler teoria.\n\n"
            "**Analogia:** imagine um assistente humano numa mesa — o cérebro é o *modelo*, "
            "o caderno de instruções é a *skill*, a calculadora/agenda são as *tools* e as folhas na mesa são a *memória*.\n\n"
            "**Próximo passo:** peça `quiz sobre " + tema + "` para testar o que você fixou!"
        )

    @staticmethod
    def _build_quiz(tema: str) -> str:
        return (
            f"**Quiz rápido sobre: {tema}**\n\n"
            "1) Em um agente de IA, qual é o papel principal de uma **Tool** (ferramenta)?\n"
            "   A) Guardar o estilo de escrita da empresa\n"
            "   B) Executar ações reais, como salvar arquivos ou fazer cálculos\n"
            "   C) Substituir completamente o modelo de linguagem\n\n"
            "2) O que é uma **Skill** neste projeto?\n"
            "   A) Um arquivo `SKILL.md` com instruções reutilizáveis de como executar uma tarefa\n"
            "   B) A senha da API do provedor de IA\n"
            "   C) Uma placa de vídeo\n\n"
            "3) Por que precisamos de **Memória** (lista `messages`) ao chamar um LLM?\n"
            "   A) Porque o modelo não lembra sozinho das mensagens anteriores\n"
            "   B) Apenas para deixar o código maior\n"
            "   C) Para evitar usar Python\n\n"
            "**Gabarito explicado:**\n"
            "- **1: B** — LLMs geram texto; tools dão a capacidade de agir no mundo real.\n"
            "- **2: A** — Skills empacotam boas práticas e só são carregadas quando necessárias.\n"
            "- **3: A** — Enviamos o histórico de mensagens a cada turno para manter o contexto."
        )


class OpenAICompatibleLLM:
    """
    Exemplo real (sem dependências extras) compatível com APIs no formato
    OpenAI Chat Completions (OpenAI, Gemini endpoint compatível, Ollama local, etc.).
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: int = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.name = model
        self.timeout = timeout

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> ModelResponse:
        payload: dict[str, Any] = {
            "model": self.name,
            "messages": messages,
        }
        if tools:
            payload["tools"] = tools

        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))

        message = body["choices"][0]["message"]
        calls: list[ToolCall] = []
        for raw_call in message.get("tool_calls", []) or []:
            fn = raw_call["function"]
            raw_args = fn.get("arguments", "{}")
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            calls.append(
                ToolCall(
                    id=raw_call.get("id", "call_1"),
                    name=fn["name"],
                    arguments=args,
                )
            )
        return ModelResponse(content=message.get("content") or "", tool_calls=calls)
