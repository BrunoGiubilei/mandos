# SPDX-License-Identifier: MIT
"""Orquestração da análise estática (Aulë, Vairë, Oromë) sobre uma run."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import armazenamento, normas
from .papeis.aulie import Aule
from .papeis.orome import Orome
from .papeis.vaire import Vaire
from .utilitarios import agora_iso


def gerar_analise(run_data: dict[str, Any], *, versao_norma: str | None = None) -> dict[str, Any]:
    """Executa a análise estática somente leitura e retorna a seção ``analise``."""
    snapshot = run_data.get("snapshot") or {}
    repo_dir = snapshot.get("snapshot_dir", "")
    if not repo_dir or not Path(repo_dir).is_dir():
        raise FileNotFoundError(
            f"Snapshot não encontrado em {repo_dir or '(vazio)'}; execute um snapshot completo primeiro."
        )
    versao = normas.resolver_versao(versao_norma or run_data.get("norma_versao"))
    regras_doc = normas.carregar_regras_estaticas(versao)
    regras = list(regras_doc.get("regras") or [])
    run_id = str(run_data.get("run_id", ""))

    aule = Aule(run_id=run_id, repo_ref=snapshot.get("ref", "HEAD"))
    inventario = aule.gerar_inventario(repo_dir)
    artefatos = aule.coletar_artefatos(repo_dir)

    orome = Orome(run_id=run_id)
    achados = orome.analisar_repo(repo_dir, regras)

    vaire = Vaire(run_id=run_id)
    rastreabilidade = vaire.construir_rastreabilidade(repo_dir, inventario, artefatos)
    for achado in achados:
        if achado.severidade == "alta":
            local = f"{achado.arquivo}:{achado.linha_inicial or '?'}"
            vaire.registrar_lacuna(
                "achado_alto",
                f"Achado {achado.id} ({achado.regra_id}): {achado.descricao}",
                severidade="alta",
                evidencias=[local],
            )

    return {
        "executada_em": agora_iso(),
        "norma_versao": versao,
        "inventario": inventario,
        "achados": [a.to_dict() for a in achados],
        "lacunas": vaire.lacunas,
        "rastreabilidade": rastreabilidade,
        "artefatos": artefatos,
        "regras": {
            "versao": regras_doc.get("versao", versao),
            "total": len(regras),
            "ids": sorted(str(r.get("id", "")) for r in regras),
        },
    }


def analisar_run(run_id: str, *, versao_norma: str | None = None) -> dict[str, Any]:
    """Carrega a run, executa análise e persiste sem perder metadados do snapshot."""
    run_data = armazenamento.carregar_run(run_id)
    analise = gerar_analise(run_data, versao_norma=versao_norma)
    atualizacoes: dict[str, Any] = {"analise": analise}
    # se já havia emissão, guarda histórico e invalida G6 atual
    if run_data.get("emissao"):
        anteriores = list(run_data.get("emissoes_anteriores") or [])
        anteriores.append(run_data["emissao"])
        atualizacoes["emissoes_anteriores"] = anteriores
        atualizacoes["emissao"] = {}
    # mantém um retrato derivado dos gates junto à revisão (recalculado a cada fase)
    projetado = {**run_data, **atualizacoes, "revisao": dict(run_data.get("revisao") or {})}
    atualizacoes["revisao"] = {"gates": normas.avaliar_gates(projetado, analise["norma_versao"])}
    return armazenamento.atualizar_run(
        run_id,
        atualizacoes,
        evento=armazenamento.novo_evento(
            "analise",
            {
                "achados": len(analise["achados"]),
                "lacunas": len(analise["lacunas"]),
                "tree_hash": run_data.get("snapshot", {}).get("tree_hash", ""),
            },
        ),
    )
