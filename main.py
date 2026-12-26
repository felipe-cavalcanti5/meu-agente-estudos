"""
main.py — Interface de linha de comando (CLI) do seu primeiro agente de estudos.

Como usar:
  python3 main.py           # conversa interativa com logs passo a passo ([TRACE])
  python3 main.py --demo    # tour automático mostrando skill, tool e memória na prática
  python3 main.py --no-trace
"""

from __future__ import annotations

import argparse
import os
import sys

from agent import StudyAgent
from models import LLMModel, MockStudyLLM, OpenAICompatibleLLM
from skill_loader import SkillLoader
from tools import build_default_registry


def build_model() -> LLMModel:
    """
    Por padrão usa o modelo simulado (zero custo, sem chave de API).
    Quando quiser testar um modelo REAL, basta definir as variáveis de ambiente:
      LLM_BASE_URL (ex: https://api.openai.com/v1 ou http://localhost:11434/v1)
      LLM_API_KEY  (sua chave, ou 'ollama' se for local)
      LLM_MODEL    (ex: gpt-4o-mini, gemini-2.5-flash, llama3.2)
    """
    base_url = os.getenv("LLM_BASE_URL")
    model_name = os.getenv("LLM_MODEL")
    api_key = os.getenv("LLM_API_KEY", "")

    if base_url and model_name:
        return OpenAICompatibleLLM(
            base_url=base_url,
            api_key=api_key,
            model=model_name,
        )
    return MockStudyLLM()


def print_help() -> None:
    print(
        "\nComandos úteis:\n"
        "  /skills   — lista as skills (SKILL.md) carregadas\n"
        "  /tools    — lista as ferramentas (tools) disponíveis\n"
        "  /memoria  — mostra o histórico atual enviado ao modelo\n"
        "  /limpar   — apaga a memória de curto prazo da conversa\n"
        "  /trace    — liga/desliga o passo a passo interno do agente\n"
        "  /ajuda    — mostra esta ajuda e exemplos de perguntas\n"
        "  sair      — encerra o programa\n"
        "\nExemplos para testar:\n"
        "  - Resumo sobre agentes de IA\n"
        "  - Gere um quiz sobre LLMs\n"
        "  - Salve uma anotação: Agentes | Um agente combina modelo, memória, skills e tools.\n"
        "  - Listar minhas anotações\n"
        "  - Buscar agentes\n"
        "  - Monte um plano de 2 horas por 5 dias\n"
    )


def show_turn(agent: StudyAgent, prompt: str, show_trace: bool) -> None:
    print(f"\nVocê > {prompt}")
    result = agent.run(prompt)
    if show_trace:
        print("\n--- TRACE (o que aconteceu por baixo dos panos) ---")
        for line in result.trace:
            print(f"  {line}")
        print("-------------------------------------------------")
    print(f"\nAgente >\n{result.answer}\n")


def run_demo(agent: StudyAgent, show_trace: bool) -> None:
    print("=== MODO DEMO: Vendo Modelo, Skills, Tools e Memória na prática ===")
    prompts = [
        "Resumo sobre agentes de IA",
        "Salve uma anotação: Conceito de Tool | Tool é uma função Python que o agente executa.",
        "Listar minhas anotações",
        "Monte um plano de 1.5 horas por 4 dias",
        "Gere um quiz sobre LLMs",
    ]
    for prompt in prompts:
        show_turn(agent, prompt, show_trace=show_trace)
    print(f"Fim do demo! Total de mensagens na memória de curto prazo: {len(agent.memory.messages)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Assistente de estudos didático com LLM")
    parser.add_argument("--demo", action="store_true", help="Executa um tour guiado automático")
    parser.add_argument("--no-trace", action="store_true", help="Oculta os logs passo a passo")
    args = parser.parse_args()

    model = build_model()
    tools = build_default_registry()
    skills = SkillLoader()
    agent = StudyAgent(model=model, tools=tools, skills=skills)
    show_trace = not args.no_trace

    print(f"🤖 Meu Agente de Estudos | Modelo: {model.name}")
    print(f"📚 Skills carregadas: {[s.name for s in skills.list_skills()]}")
    print(f"🛠️  Tools disponíveis: {[t.name for t in tools.list_tools()]}")

    if args.demo:
        run_demo(agent, show_trace=show_trace)
        return 0

    print("Digite /ajuda para ver exemplos ou 'sair' para encerrar.\n")
    while True:
        try:
            user_input = input("Você > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nAté mais!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"sair", "exit", "quit"}:
            print("Bons estudos! Até mais!")
            break
        if user_input == "/ajuda":
            print_help()
            continue
        if user_input == "/skills":
            print("\nSkills carregadas:")
            for s in skills.list_skills():
                print(f"  - {s.name}: {s.description} ({s.path})")
            print()
            continue
        if user_input == "/tools":
            print("\nTools disponíveis:")
            for t in tools.list_tools():
                print(f"  - {t.name}: {t.description}")
            print()
            continue
        if user_input == "/memoria":
            print(f"\nMensagens na memória ({len(agent.memory.messages)}):")
            for i, msg in enumerate(agent.memory.messages, start=1):
                role = msg.get("role")
                preview = str(msg.get("content", "")).replace("\n", " ")[:90]
                extra = f" | tool_calls={msg['tool_calls']}" if "tool_calls" in msg else ""
                print(f"  {i}. [{role}] {preview}{extra}")
            print()
            continue
        if user_input == "/limpar":
            agent.memory.clear()
            print("Memória de curto prazo limpa!\n")
            continue
        if user_input == "/trace":
            show_trace = not show_trace
            print(f"TRACE {'ligado' if show_trace else 'desligado'}.\n")
            continue

        show_turn(agent, user_input, show_trace=show_trace)
    return 0


if __name__ == "__main__":
    sys.exit(main())
