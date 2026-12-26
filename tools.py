"""
tools.py — Ferramentas (Tools / Function Calling) que o agente pode executar.

Um LLM sozinho só gera texto. Quando damos "tools" para ele, ele consegue
decidir chamar funções Python reais para:
- salvar e buscar anotações em arquivo (memória de longo prazo),
- fazer cálculos exatos,
- interagir com o mundo externo.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

DATA_DIR = Path(__file__).parent / "data"
NOTES_FILE = DATA_DIR / "notas.json"


def _load_notes() -> list[dict[str, str]]:
    if not NOTES_FILE.exists():
        return []
    try:
        return json.loads(NOTES_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []


def _save_notes(notes: list[dict[str, str]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    NOTES_FILE.write_text(
        json.dumps(notes, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def salvar_anotacao(titulo: str, conteudo: str) -> str:
    """Salva uma anotação de estudo no arquivo data/notas.json."""
    notes = _load_notes()
    nota = {
        "id": str(len(notes) + 1),
        "titulo": titulo.strip(),
        "conteudo": conteudo.strip(),
        "criada_em": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    notes.append(nota)
    _save_notes(notes)
    return f"Anotação #{nota['id']} salva com sucesso: '{nota['titulo']}'."


def listar_anotacoes() -> str:
    """Lista todas as anotações de estudo salvas."""
    notes = _load_notes()
    if not notes:
        return "Nenhuma anotação salva ainda."
    linhas = [
        f"- #{n['id']} | {n['titulo']} ({n['criada_em']}): {n['conteudo']}"
        for n in notes
    ]
    return "Anotações salvas:\n" + "\n".join(linhas)


def buscar_anotacao(termo: str) -> str:
    """Busca anotações que contenham um termo no título ou conteúdo."""
    termo_lower = termo.strip().lower()
    notes = _load_notes()
    encontradas = [
        n
        for n in notes
        if termo_lower in n["titulo"].lower() or termo_lower in n["conteudo"].lower()
    ]
    if not encontradas:
        return f"Nenhuma anotação encontrada contendo '{termo}'."
    linhas = [f"- #{n['id']} | {n['titulo']}: {n['conteudo']}" for n in encontradas]
    return f"Resultados para '{termo}':\n" + "\n".join(linhas)


def calcular_plano_estudo(horas_por_dia: float, dias: int) -> str:
    """Calcula o total de horas e blocos Pomodoro (25 min foco / 5 min pausa)."""
    horas = float(horas_por_dia)
    total_dias = int(dias)
    if horas <= 0 or total_dias <= 0:
        return "Informe valores positivos para horas por dia e número de dias."

    total_horas = horas * total_dias
    pomodoros_dia = max(1, round((horas * 60) / 30))
    return (
        f"Plano calculado: {horas:g}h/dia por {total_dias} dias = {total_horas:g}h no total.\n"
        f"Sugestão de ritmo: cerca de {pomodoros_dia} bloco(s) Pomodoro por dia "
        "(25 min de foco + 5 min de pausa)."
    )


@dataclass
class ToolDefinition:
    """Descreve uma ferramenta tanto para o Python quanto para o LLM."""

    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., str]

    def to_schema(self) -> dict[str, Any]:
        """Formato parecido com o JSON Schema usado por OpenAI/Gemini/Anthropic."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


class ToolRegistry:
    """Catálogo central das ferramentas disponíveis para o agente."""

    def __init__(self, tools: list[ToolDefinition] | None = None) -> None:
        self._tools: dict[str, ToolDefinition] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> list[ToolDefinition]:
        return list(self._tools.values())

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.to_schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        if name not in self._tools:
            return f"Erro: ferramenta '{name}' não existe."
        tool = self._tools[name]
        try:
            return tool.func(**arguments)
        except TypeError as exc:
            return f"Erro nos argumentos de '{name}': {exc}"
        except Exception as exc:  # pragma: no cover - defensive error message
            return f"Erro ao executar '{name}': {exc}"


def build_default_registry() -> ToolRegistry:
    """Cria o registro padrão de ferramentas do assistente de estudos."""
    return ToolRegistry(
        [
            ToolDefinition(
                name="salvar_anotacao",
                description="Salva uma nova anotação de estudo em disco.",
                parameters={
                    "type": "object",
                    "properties": {
                        "titulo": {"type": "string", "description": "Título curto da anotação"},
                        "conteudo": {"type": "string", "description": "Texto da anotação"},
                    },
                    "required": ["titulo", "conteudo"],
                },
                func=salvar_anotacao,
            ),
            ToolDefinition(
                name="listar_anotacoes",
                description="Lista todas as anotações de estudo salvas.",
                parameters={"type": "object", "properties": {}},
                func=listar_anotacoes,
            ),
            ToolDefinition(
                name="buscar_anotacao",
                description="Busca anotações por palavra-chave no título ou conteúdo.",
                parameters={
                    "type": "object",
                    "properties": {
                        "termo": {"type": "string", "description": "Palavra-chave de busca"}
                    },
                    "required": ["termo"],
                },
                func=buscar_anotacao,
            ),
            ToolDefinition(
                name="calcular_plano_estudo",
                description="Calcula o total de horas e blocos Pomodoro para um período.",
                parameters={
                    "type": "object",
                    "properties": {
                        "horas_por_dia": {"type": "number", "description": "Horas por dia"},
                        "dias": {"type": "integer", "description": "Quantidade de dias"},
                    },
                    "required": ["horas_por_dia", "dias"],
                },
                func=calcular_plano_estudo,
            ),
        ]
    )
