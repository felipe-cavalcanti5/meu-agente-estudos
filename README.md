# Meu Agente de Estudos (Projeto Didático de LLM)

Um projeto simples em **Python puro** (sem bibliotecas externas!) feito para você aprender na prática os principais conceitos de aplicações baseadas em LLM:

| Conceito | O que é na prática | Arquivo no projeto |
| --- | --- | --- |
| **Modelo (LLM)** | O "cérebro" que lê mensagens e decide responder em texto ou pedir uma ferramenta. | [`models.py`](models.py) |
| **Agente (Loop)** | O orquestrador que junta memória, skills, modelo e ferramentas em um ciclo. | [`agent.py`](agent.py) |
| **Skill** | Instruções reutilizáveis em Markdown (`SKILL.md`) carregadas só quando necessárias. | [`skills/`](skills/) e [`skill_loader.py`](skill_loader.py) |
| **Tool (Function Calling)** | Funções Python reais que o agente executa (salvar/buscar notas, calcular plano). | [`tools.py`](tools.py) |
| **Memória** | Curto prazo (`messages` da conversa) e longo prazo (anotações em `data/notas.json`). | [`memory.py`](memory.py) e `data/notas.json` |

## Como rodar

No terminal, dentro da pasta `meu_agente_estudos`:

```bash
# 1. Ver o tour automático (ótimo para começar)
python3 main.py --demo

# 2. Conversar no modo interativo
python3 main.py
```

## O que experimentar no modo interativo

- `Resumo sobre agentes de IA` → ativa a skill `resumo`
- `Gere um quiz sobre LLMs` → ativa a skill `quiz`
- `Salve uma anotação: RAG | Técnica para buscar documentos antes de responder.` → chama a tool `salvar_anotacao`
- `Listar minhas anotações` → chama a tool `listar_anotacoes`
- `Buscar RAG` → chama a tool `buscar_anotacao`
- `Monte um plano de 2 horas por 5 dias` → chama a tool `calcular_plano_estudo`

Comandos especiais da CLI:
- `/skills` — mostra as skills carregadas
- `/tools` — mostra as tools disponíveis
- `/memoria` — inspeciona o histórico de mensagens enviado ao modelo
- `/trace` — liga/desliga o passo a passo interno
- `/limpar` — limpa a memória de curto prazo

## Como criar sua primeira Skill

1. Crie uma pasta `skills/flashcards/`.
2. Dentro dela, crie `SKILL.md`:

```markdown
---
name: flashcards
description: Cria cartões de pergunta e resposta para revisão rápida.
---

# Skill: Flashcards

Crie 3 flashcards no formato:
- **Frente:** pergunta curta
- **Verso:** resposta direta
```

3. Ajuste a seleção em [`skill_loader.py`](skill_loader.py) (`select_for_message`) para ativá-la!

## Como trocar o modelo simulado por um modelo REAL depois

O arquivo [`models.py`](models.py) já traz a classe `OpenAICompatibleLLM`. Basta definir 3 variáveis de ambiente antes de rodar `python3 main.py`:

```bash
# Exemplo com OpenAI
export LLM_BASE_URL="https://api.openai.com/v1"
export LLM_API_KEY="sua-chave-aqui"
export LLM_MODEL="gpt-4o-mini"
python3 main.py
```

Também funciona com endpoints compatíveis de **Gemini** ou **Ollama local** (ex: `http://localhost:11434/v1`).
