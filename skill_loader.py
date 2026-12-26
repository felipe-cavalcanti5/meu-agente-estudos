"""
skill_loader.py — Carregador de Skills (habilidades reutilizáveis em Markdown).

Uma Skill é um pacote de instruções especializadas (ex: "como resumir bem" ou
"como montar um quiz") guardado em skills/<nome>/SKILL.md.

Padrão moderno de agentes (progressive disclosure):
1. No início, mostramos apenas o `name` e `description` de cada skill (economiza tokens).
2. Só carregamos o corpo completo da skill quando ela é relevante para o pedido do usuário.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Skill:
    name: str
    description: str
    instructions: str
    path: Path


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    """Faz parsing simples do cabeçalho YAML entre linhas '---'."""
    if not raw_text.startswith("---"):
        return {}, raw_text.strip()

    parts = raw_text.split("---", 2)
    if len(parts) < 3:
        return {}, raw_text.strip()

    meta_block, body = parts[1], parts[2]
    meta: dict[str, str] = {}
    for line in meta_block.splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body.strip()


class SkillLoader:
    """Descobre e ativa skills armazenadas em arquivos SKILL.md."""

    def __init__(self, skills_dir: Path | None = None) -> None:
        self.skills_dir = skills_dir or (Path(__file__).parent / "skills")
        self.skills: dict[str, Skill] = {}
        self.reload()

    def reload(self) -> None:
        self.skills.clear()
        if not self.skills_dir.exists():
            return
        for skill_file in sorted(self.skills_dir.glob("*/SKILL.md")):
            raw = skill_file.read_text(encoding="utf-8")
            meta, body = _parse_frontmatter(raw)
            name = meta.get("name") or skill_file.parent.name
            description = meta.get("description") or "Skill sem descrição."
            self.skills[name] = Skill(
                name=name,
                description=description,
                instructions=body,
                path=skill_file,
            )

    def list_skills(self) -> list[Skill]:
        return list(self.skills.values())

    def get(self, name: str) -> Skill | None:
        return self.skills.get(name)

    def select_for_message(self, user_message: str) -> Skill | None:
        """Escolhe automaticamente uma skill relevante para a mensagem do usuário."""
        text = user_message.lower()
        if any(p in text for p in ("quiz", "perguntas", "questões", "questoes", "simulado", "teste")):
            return self.skills.get("quiz")
        if any(p in text for p in ("resum", "expliq", "o que é", "o que e", "entender")):
            return self.skills.get("resumo")
        return None
