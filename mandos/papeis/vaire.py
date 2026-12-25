# SPDX-License-Identifier: MIT
"""Vairë — O Revisor.

Responsável por:
- Verificar rastreabilidade: requisito ↔ código ↔ teste ↔ documentação ↔ decisão;
- Identificar lacunas na matriz de rastreabilidade;
- Registrar decisões humanas explícitas;
- Mostrar perguntas pendentes e áreas não cobertas.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..modelo import Evidencia, DecisaoHumana, json_canonico, hash_json
from ..utilitarios import rodar, normalizar_relativo


class Vairë:
    """O Revisor — verifica rastreabilidade e preenche a matriz de decisões."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.matriz_rastreabilidade: dict = {}  # requisito -> [codigo, teste, doc, decisao]
        self.lacunas: list[dict] = []  # {"tipo": "...", "descricao": "...", "severidade": "..."}
        self.decisoes: list[DecisaoHumana] = []
        self.achados_confirmados: list[Evidencia] = []

    def adicionar_linha_rastreabilidade(
        self,
        requisito: str,
        codigo_ref: str,
        teste_ref: str | None = None,
        doc_ref: str | None = None,
        decisao_id: str | None = None,
    ) -> None:
        """Adiciona uma linha à matriz de rastreabilidade."""
        entry = {
            "requisito": requisito,
            "codigo_ref": codigo_ref,
            "teste_ref": teste_ref,
            "doc_ref": doc_ref,
            "decisao_id": decisao_id,
        }
        self.matriz_rastreabilidade.setdefault(requisito, []).append(entry)

    def registrar_lacuna(
        self,
        tipo: str,
        descricao: str,
        severidade: str = "media",
        evidencias: list[str] | None = None,
    ) -> dict:
        """Registra uma lacuna de rastreabilidade ou risco."""
        lacuna = {
            "id": f"lacuna-{len(self.lacunas) + 1}",
            "tipo": tipo,
            "descricao": descricao,
            "severidade": severidade,
            "evidencias": evidencias or [],
            "timestamp": __import__("datetime").datetime.now(timezone.utc).isoformat(),
        }
        self.lacunas.append(lacuna)
        return lacuna

    def registrar_decisao(
        self,
        titulo: str,
        descricao: str,
        aceito: bool,
        justificativa: str,
        revisor: str = "desconhecido",
    ) -> DecisaoHumana:
        """Registra uma decisão humana explícita."""
        decisao = DecisaoHumana(
            id=f"dec-{len(self.decisoes) + 1:03d}",
            titulo=titulo,
            descricao=descricao,
            aceito=aceito,
            justificativa=justificativa,
            revisor=revisor,
        )
        self.decisoes.append(decisao)
        return decisao

    def confirmar_achado(self, achado: Evidencia) -> None:
        """Confirma um achado do Construtor, registrando a decisão."""
        self.achados_confirmados.append(achado)

    def to_dict(self) -> dict:
        """Exporta o estado do Revisor."""
        return {
            "run_id": self.run_id,
            "matriz_rastreabilidade": {
                k: [str(x) for x in v] for k, v in self.matriz_rastreabilidade.items()
            },
            "lacunas": self.lacunas,
            "decisoes": [d.to_dict() for d in self.decisoes],
            "achados_confirmados": [a.to_dict() for a in self.achados_confirmados],
        }

    @staticmethod
    def from_dict(d: dict) -> "Vairë":
        revisor = Vairë(run_id=d.get("run_id", ""))
        revisor.matriz_rastreabilidade = d.get("matriz_rastreabilidade", {})
        revisor.lacunas = d.get("lacunas", [])
        revisor.decisoes = [
            DecisaoHumana.from_dict(dc) for dc in d.get("decisoes", [])
        ]
        revisor.achados_confirmados = [
            # Reconstruir Evidência seria complexo; guardamos resumo
            {"tipo": a.get("tipo", ""), "descricao": a.get("descricao", "")}
            for a in d.get("achados_confirmados", [])
        ]
        return revisor
