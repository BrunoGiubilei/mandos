# SPDX-License-Identifier: MIT
"""Vairë — O Revisor.

Responsável por:
- Verificar rastreabilidade: requisito ↔ código ↔ teste ↔ documentação ↔ decisão;
- Identificar lacunas;
- Registrar decisões humanas explícitas (sempre com revisor e justificativa).
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from ..arquivos import iterar_arquivos, ler_texto_seguro
from ..inventario import eh_arquivo_codigo
from ..modelo import DecisaoHumana, Evidencia

_ID_REQUISITO = re.compile(r"\b(?:REQ|RF|RNF|US|REQUISITO)[-_ ]?\d+\b", re.IGNORECASE)


def _agora() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Vaire:
    """O Revisor — verifica rastreabilidade e preenche a matriz de decisões."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.matriz_rastreabilidade: list[dict] = []
        self.lacunas: list[dict] = []
        self.decisoes: list[DecisaoHumana] = []
        self.achados_confirmados: list[Evidencia] = []

    def adicionar_linha_rastreabilidade(
        self,
        requisito: str,
        codigo_ref: str | None = None,
        teste_ref: str | None = None,
        doc_ref: str | None = None,
        decisao_id: str | None = None,
        status: str | None = None,
    ) -> None:
        if status is None:
            status = "verificado" if codigo_ref else "nao_verificado"
        self.matriz_rastreabilidade.append(
            {
                "requisito": requisito,
                "codigo_ref": codigo_ref,
                "teste_ref": teste_ref,
                "doc_ref": doc_ref,
                "decisao_id": decisao_id,
                "status": status,
            }
        )

    def construir_rastreabilidade(
        self,
        repo_dir: str | Path,
        inventario: dict | None = None,
        artefatos: dict | None = None,
    ) -> list[dict]:
        """Heurística conservadora: só liga IDs de requisito encontrados em docs."""
        raiz = Path(repo_dir)
        if not raiz.is_dir():
            raise ValueError(f"Diretório de repositório inexistente: {repo_dir}")
        artefatos = artefatos or {}
        inventario = inventario or {}
        docs = list(artefatos.get("requisitos") or [])
        # também procura IDs em documentação genérica
        for rel in inventario.get("documentacao") or []:
            if rel not in docs:
                docs.append(rel)

        ids_por_doc: dict[str, set[str]] = {}
        for rel in docs:
            texto = ler_texto_seguro(raiz / rel) or ""
            ids = {m.group(0).upper() for m in _ID_REQUISITO.finditer(texto)}
            if ids:
                ids_por_doc[rel] = ids

        todos_ids = sorted({i for ids in ids_por_doc.values() for i in ids})
        if not todos_ids:
            self.matriz_rastreabilidade = []
            return []

        # indexa arquivos de código/teste uma vez
        arquivos_codigo: list[tuple[str, str]] = []
        arquivos_teste: list[str] = []
        for rel, caminho in iterar_arquivos(raiz, pular_ignorados=True):
            if caminho.is_symlink() or not caminho.is_file():
                continue
            if "/tests/" in f"/{rel}" or "/testes/" in f"/{rel}" or Path(rel).name.startswith("test_") or Path(rel).name.endswith("_test.py"):
                arquivos_teste.append(rel)
            elif eh_arquivo_codigo(rel):
                arquivos_codigo.append((rel, ler_texto_seguro(caminho) or ""))

        for req_id in todos_ids[:200]:
            doc_ref = next((rel for rel, ids in sorted(ids_por_doc.items()) if req_id in ids), None)
            codigo_ref = None
            for rel, texto in arquivos_codigo:
                if req_id in texto.upper():
                    codigo_ref = rel
                    break
            teste_ref = None
            for rel in arquivos_teste:
                texto = ler_texto_seguro(raiz / rel) or ""
                if req_id in texto.upper():
                    teste_ref = rel
                    break
            self.adicionar_linha_rastreabilidade(
                requisito=req_id,
                codigo_ref=codigo_ref,
                teste_ref=teste_ref,
                doc_ref=doc_ref,
            )
        return self.matriz_rastreabilidade

    def registrar_lacuna(
        self,
        tipo: str,
        descricao: str,
        severidade: str = "media",
        evidencias: list[str] | None = None,
    ) -> dict:
        lacuna = {
            "id": f"lacuna-{len(self.lacunas) + 1:03d}",
            "tipo": tipo,
            "descricao": descricao,
            "severidade": severidade,
            "evidencias": evidencias or [],
            "timestamp": _agora(),
        }
        self.lacunas.append(lacuna)
        return lacuna

    def registrar_decisao(
        self,
        titulo: str,
        descricao: str,
        aceito: bool,
        justificativa: str,
        revisor: str = "",
        achado_id: str = "",
        decisao: str | None = None,
        severidade_ajustada: str | None = None,
    ) -> DecisaoHumana:
        if not revisor.strip():
            raise ValueError("Revisor humano obrigatório.")
        if not justificativa.strip():
            raise ValueError("Justificativa obrigatória.")
        if decisao is None:
            decisao = "risco_aceito" if aceito else "pendente"
        dec = DecisaoHumana(
            id=f"dec-{len(self.decisoes) + 1:03d}",
            achado_id=achado_id,
            decisao=decisao,
            titulo=titulo,
            descricao=descricao,
            aceito=aceito,
            justificativa=justificativa.strip(),
            timestamp=_agora(),
            revisor=revisor.strip(),
            severidade_ajustada=severidade_ajustada,
        )
        self.decisoes.append(dec)
        return dec

    def confirmar_achado(self, achado: Evidencia) -> None:
        self.achados_confirmados.append(achado)

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "matriz_rastreabilidade": self.matriz_rastreabilidade,
            "lacunas": self.lacunas,
            "decisoes": [d.to_dict() for d in self.decisoes],
            "achados_confirmados": [a.to_dict() for a in self.achados_confirmados],
        }

    @staticmethod
    def from_dict(d: dict) -> "Vaire":
        revisor = Vaire(run_id=d.get("run_id", ""))
        matriz = d.get("matriz_rastreabilidade", [])
        if isinstance(matriz, dict):
            # compatibilidade com formato antigo requisito -> [refs]
            for req, refs in matriz.items():
                for ref in refs or []:
                    revisor.adicionar_linha_rastreabilidade(requisito=str(req), codigo_ref=str(ref))
        else:
            revisor.matriz_rastreabilidade = list(matriz or [])
        revisor.lacunas = list(d.get("lacunas", []) or [])
        revisor.decisoes = [DecisaoHumana.from_dict(dc) for dc in d.get("decisoes", []) or []]
        revisor.achados_confirmados = [
            Evidencia.from_dict(a) if isinstance(a, dict) else a
            for a in d.get("achados_confirmados", []) or []
        ]
        return revisor


# Alias com nome acentuado usado em contextos de documentação/CLI.
Vairë = Vaire
