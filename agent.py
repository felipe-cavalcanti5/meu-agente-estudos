"""
agent.py — O Agente (orquestrador / loop).

É aqui que todos os conceitos se encontram:
1. O agente recebe a mensagem do usuário e guarda na MEMÓRIA.
2. Verifica se alguma SKILL relevante deve ser carregada.
3. Envia (System Prompt + Skill + Memória + lista de Tools) para o MODELO.
4. Se o MODELO pedir uma TOOL, o agente executa a função Python e devolve
   o resultado ao MODELO até receber uma resposta final em texto.
"""

from __future__ import annotations

from dataclasses import dataclass

from memory import ConversationMemory
from models import LLMModel
from skill_loader import SkillLoader
from tools import ToolRegistry

DEFAULT_SYSTEM_PROMPT = (
    "Você é um assistente de estudos didático e paciente em português. "
    "Ajude o usuário a aprender na prática usando explicações simples, "
    "resumos claros, quizzes e anotações."
)


@dataclass
class AgentTurnResult:
    answer: str
    trace: list[str]


class StudyAgent:
    """Agente didático que expõe passo a passo cada decisão no `trace`."""

    def __init__(
        self,
        model: LLMModel,
        tools: ToolRegistry,
        skills: SkillLoader,
        system_prompt: str = DEFAULT_SYSTEM_PROMPT,
        max_steps: int = 4,
    ) -> None:
        self.model = model
        self.tools = tools
        self.skills = skills
        self.memory = ConversationMemory(system_prompt=system_prompt)
        self.max_steps = max_steps

    def run(self, user_message: str) -> AgentTurnResult:
        trace: list[str] = []

        # 1. Memória: registra a pergunta do usuário
        self.memory.add_user(user_message)
        trace.append(f"[MEMÓRIA] Mensagem do usuário adicionada (total={len(self.memory.messages)}).")

        # 2. Skill: progressive disclosure (carrega apenas se relevante)
        active_skill = self.skills.select_for_message(user_message)
        extra_context = ""
        if active_skill:
            extra_context = (
                f"Skill ativa: {active_skill.name}\n"
                f"Siga estas instruções:\n{active_skill.instructions}"
            )
            trace.append(f"[SKILL] Carregada skill '{active_skill.name}' de {active_skill.path.name}.")
        else:
            trace.append("[SKILL] Nenhuma skill específica necessária neste turno.")

        tool_schemas = self.tools.schemas()

        # 3. Loop do agente: pensa (modelo) -> age (tool) -> observa (resultado) -> responde
        for step in range(1, self.max_steps + 1):
            messages = self.memory.build_messages(extra_system_context=extra_context)
            trace.append(
                f"[MODELO] Passo {step}: chamando '{self.model.name}' "
                f"com {len(messages)} msg(s) e {len(tool_schemas)} tool(s)."
            )
            response = self.model.generate(messages=messages, tools=tool_schemas)

            if not response.tool_calls:
                self.memory.add_assistant(response.content)
                trace.append("[AGENTE] Resposta final gerada e salva na memória.")
                return AgentTurnResult(answer=response.content, trace=trace)

            # Modelo solicitou chamar uma ou mais ferramentas
            self.memory.add_assistant(
                response.content,
                tool_calls=[
                    {"id": tc.id, "name": tc.name, "arguments": tc.arguments}
                    for tc in response.tool_calls
                ],
            )
            for tc in response.tool_calls:
                trace.append(f"[TOOL] Executando `{tc.name}({tc.arguments})`...")
                result = self.tools.execute(tc.name, tc.arguments)
                self.memory.add_tool_result(
                    tool_name=tc.name,
                    result=result,
                    tool_call_id=tc.id,
                )
                trace.append(f"[TOOL] Retorno adicionado à memória: {result.splitlines()[0]}")

        fallback = "Atingi o limite de passos do loop do agente sem concluir a resposta."
        trace.append("[AGENTE] Limite max_steps atingido.")
        return AgentTurnResult(answer=fallback, trace=trace)
