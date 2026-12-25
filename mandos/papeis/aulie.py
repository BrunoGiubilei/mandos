# SPDX-License-Identifier: MIT
"""Aulë — O Construtor.

Responsável por:
- Garantir o snapshot correto do repositório;
- Inventário de linguagens, módulos e dependências;
- Coleta de artefatos de construção (requisitos, ADRs, prompts, documentação);
- Organizar o que o projeto produziu antes da revisão, sem executá-lo.
"""

from __future__ import annotations

import re
from pathlib import Path

from ..arquivos import iterar_arquivos
from ..inventario import construir_inventario
from ..modelo import Evidencia


def _detectar_artefatos(repo_dir: Path) -> dict[str, list[str]]:
    requisitos: list[str] = []
    adrs: list[str] = []
    prompts: list[str] = []
    documentos: list[str] = []
    for rel, caminho in iterar_arquivos(repo_dir, pular_ignorados=True):
        if caminho.is_symlink() or not caminho.is_file():
            continue
        baixo = rel.lower()
        nome = Path(baixo).name
        if nome.startswith("readme") or nome.startswith("contributing") or nome.startswith("changelog"):
            documentos.append(rel)
        if any(k in baixo for k in ("requisit", "requirement", "requirements", "spec")):
            if not nome.startswith("requirements") or nome.endswith(".md"):
                requisitos.append(rel)
        if re.search(r"(?:^|[/_.-])adrs?(?:[/_.-]|$)", baixo):
            adrs.append(rel)
        if "prompt" in baixo:
            prompts.append(rel)
    return {
        "requisitos": sorted(set(requisitos)),
        "adrs": sorted(set(adrs)),
        "prompts": sorted(set(prompts)),
        "documentos": sorted(set(documentos)),
    }


class Aule:
    """O Construtor — coleta e organiza o que a equipe construiu."""

    def __init__(self, run_id: str, repo_ref: str | None = None):
        self.run_id = run_id
        self.repo_ref = repo_ref or "HEAD"
        self.achados: list[Evidencia] = []
        self.inventario: dict = {
            "linguagens": {},
            "arquivos": [],
            "modulos": {},
            "dependencias": [],
        }
        self.artefatos: dict[str, list[str]] = {
            "requisitos": [],
            "adrs": [],
            "prompts": [],
            "documentos": [],
        }

    def registrar_achado(self, evidencia: Evidencia) -> None:
        self.achados.append(evidencia)

    def gerar_inventario(self, repo_dir: str | Path) -> dict:
        repo_path = Path(repo_dir)
        if not repo_path.is_dir():
            raise ValueError(f"Diretório de repositório inexistente: {repo_dir}")
        self.inventario = construir_inventario(repo_path)
        return self.inventario

    def coletar_artefatos(self, repo_dir: str | Path) -> dict[str, list[str]]:
        repo_path = Path(repo_dir)
        if not repo_path.is_dir():
            raise ValueError(f"Diretório de repositório inexistente: {repo_dir}")
        self.artefatos = _detectar_artefatos(repo_path)
        return self.artefatos

    def registrar_prompt(self, prompt: str, descricao: str) -> Evidencia:
        ev = Evidencia(
            tipo="prompt",
            descricao=descricao,
            arquivo="prompts.md",
            evidencia_raw=prompt[:500] if prompt else "",
            severidade="baixa",
            observacoes="Entrada do Construtor (Aulë)",
        )
        self.registrar_achado(ev)
        return ev

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "repo_ref": self.repo_ref,
            "inventario": self.inventario,
            "artefatos": self.artefatos,
            "achados": [a.to_dict() for a in self.achados],
        }

    @staticmethod
    def from_dict(d: dict) -> "Aule":
        construtor = Aule(run_id=d.get("run_id", ""), repo_ref=d.get("repo_ref"))
        construtor.inventario = d.get("inventario", construtor.inventario)
        construtor.artefatos = d.get("artefatos", construtor.artefatos)
        for a in d.get("achados", []):
            construtor.registrar_achado(Evidencia.from_dict(a))
        return construtor


# Alias com nome acentuado usado em contextos de documentação/CLI.
Aulë = Aule
