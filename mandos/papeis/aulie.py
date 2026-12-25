# SPDX-License-Identifier: MIT
"""Aulë — O Construtor.

Responsável por:
- Garantir o snapshot correto do repositório;
- Inventário de linguagens, módulos e dependências;
- Registro de artefatos de construção (prompts, requisitos, ADRs);
- Organizar o que o projeto produziu antes da revisão.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..modelo import Evidencia, json_canonico, hash_json
from ..utilitarios import rodar, sha256_arquivo, normalizar_relativo


class Aule:
    """O Construtor — coleta e organiza o que a equipe construiu."""

    def __init__(self, run_id: str, repo_ref: str | None = None):
        self.run_id = run_id
        self.repo_ref = repo_ref or "HEAD"
        self.achados: list[Evidencia] = []
        self.inventario: dict = {"linguagens": {}, "arquivos": [], "modulos": {}, "dependencias": []}

    def registrar_achado(self, evidencia: Evidencia) -> None:
        """Registra um achado (ex: padrão de arquitetura, segredo exposto)."""
        self.achados.append(evidencia)

    def gerar_inventario(self, repo_dir: str | Path) -> dict:
        """Gera o inventário básico do repositório."""
        from .snapshot import _build_inventory
        repo_path = Path(repo_dir)
        if not repo_path.is_dir():
            raise ValueError(f"Diretório de repositório inexistente: {repo_dir}")
        self.inventario = _build_inventory(repo_path)
        return self.inventario

    def registrar_prompt(self, prompt: str, descricao: str) -> Evidencia:
        """Registra um prompt de construção como evidência."""
        ev = Evidencia(
            tipo="prompt",
            descricao=descricao,
            arquivo="prompts.md",
            evidencia_raw=prompt[:500] if prompt else "",
            severidade="info",
            observacoes="Entrada do Construtor (Aulë)",
        )
        self.registrar_achado(ev)
        return ev

    def to_dict(self) -> dict:
        """Exporta o estado do Construtor para dicionário."""
        return {
            "run_id": self.run_id,
            "repo_ref": self.repo_ref,
            "achados": [a.to_dict() for a in self.achados],
            "inventario": self.inventario,
        }

    @staticmethod
    def from_dict(d: dict) -> "Aule":
        construtor = Aule(run_id=d.get("run_id", ""), repo_ref=d.get("repo_ref"))
        for a in d.get("achados", []):
            from .modelo import Evidencia
            construtor.registrar_achado(Evidencia.from_dict(a))
        construtor.inventario = d.get("inventario", {})
        return construtor
