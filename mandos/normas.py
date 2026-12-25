# SPDX-License-Identifier: MIT
"""Carregamento de normas versionadas e avaliação dos gates G1–G6."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import armazenamento
from .modelo import CONFIRMACOES_VALIDAS, DECISOES_VALIDAS
from .utilitarios import escrever_json_atomico, ler_json

NORMAS_DIR = Path(__file__).resolve().parent / "normas"
URL_NORMA_PADRAO = "https://brunogiubilei.github.io/mandos/normas/index.json"
_VERSAO_RE = re.compile(r"^\d+\.\d+\.\d+$")


def _chave_versao(versao: str) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in versao.split("."))
    except ValueError:
        return (0,)


def versoes_embarcadas() -> list[str]:
    if not NORMAS_DIR.is_dir():
        return []
    versoes = [
        p.name
        for p in NORMAS_DIR.iterdir()
        if p.is_dir() and _VERSAO_RE.fullmatch(p.name) and (p / "regras.json").is_file()
    ]
    return sorted(versoes, key=_chave_versao)


def versao_atual() -> str:
    versoes = versoes_embarcadas()
    if not versoes:
        raise FileNotFoundError(f"Nenhuma norma embarcada em {NORMAS_DIR}")
    return versoes[-1]


def resolver_versao(versao: str | None = None) -> str:
    if not versao:
        return versao_atual()
    versao = str(versao).strip()
    if versao not in versoes_embarcadas():
        raise ValueError(
            f"Norma desconhecida: {versao}. Versões embarcadas: {', '.join(versoes_embarcadas())}"
        )
    return versao


def _norma_dir(versao: str | None = None) -> Path:
    return NORMAS_DIR / resolver_versao(versao)


def carregar_regras(versao: str | None = None) -> dict[str, Any]:
    d = _norma_dir(versao)
    caminho = d / "regras.json"
    dados = ler_json(caminho)
    if not isinstance(dados, dict):
        raise ValueError(f"regras.json inválido em {caminho}")
    dados.setdefault("versao", d.name)
    return dados


def carregar_regras_estaticas(versao: str | None = None) -> dict[str, Any]:
    d = _norma_dir(versao)
    caminho = d / "regras_estaticas.json"
    if not caminho.is_file():
        return {"versao": d.name, "regras": []}
    dados = ler_json(caminho)
    if not isinstance(dados, dict):
        raise ValueError(f"regras_estaticas.json inválido em {caminho}")
    dados.setdefault("versao", d.name)
    dados.setdefault("regras", [])
    return dados


def arquivos_norma(versao: str | None = None) -> dict[str, Path]:
    d = _norma_dir(versao)
    return {
        "diretorio": d,
        "regras": d / "regras.json",
        "regras_estaticas": d / "regras_estaticas.json",
        "norma": d / "norma.md",
        "checklist": d / "checklist.md",
    }


def _gate(regras: dict, gate_id: str, atendido: bool, evidencias: list[str], pendencia: str) -> dict[str, Any]:
    info = (regras.get("gates") or {}).get(gate_id, {})
    return {
        "obrigatorio": bool(info.get("obrigatorio", True)),
        "descricao": info.get("descricao", ""),
        "atendido": bool(atendido),
        "evidencias": evidencias,
        "pendencia": "" if atendido else pendencia,
    }


def _decisoes_validas(run: dict) -> tuple[bool, list[str]]:
    achados = run.get("analise", {}).get("achados", []) or []
    decisoes = run.get("revisao", {}).get("decisoes", []) or []
    problemas: list[str] = []
    por_achado: dict[str, dict] = {}
    for d in decisoes:
        if not isinstance(d, dict):
            problemas.append("decisão malformada")
            continue
        aid = str(d.get("achado_id", ""))
        if aid:
            por_achado[aid] = d
        if d.get("decisao") not in DECISOES_VALIDAS:
            problemas.append(f"decisão {d.get('id', '?')} com valor inválido")
        if not str(d.get("revisor", "")).strip():
            problemas.append(f"decisão {d.get('id', '?')} sem revisor")
        if not str(d.get("justificativa", "")).strip():
            problemas.append(f"decisão {d.get('id', '?')} sem justificativa")
        if not str(d.get("timestamp", "")).strip():
            problemas.append(f"decisão {d.get('id', '?')} sem timestamp")
    for achado in achados:
        aid = str(achado.get("id", ""))
        d = por_achado.get(aid)
        if not d:
            problemas.append(f"achado {aid or '?'} sem decisão registrada")
        elif d.get("decisao") == "pendente":
            problemas.append(f"achado {aid} ainda pendente")
    return (not problemas), problemas


def avaliar_gates(run_data: dict, versao: str | None = None) -> dict[str, dict[str, Any]]:
    """Avalia G1–G5 e o estado de G6 (assinatura ocorre na emissão)."""
    versao = resolver_versao(versao or run_data.get("norma_versao"))
    regras = carregar_regras(versao)
    snapshot = run_data.get("snapshot", {}) or {}
    analise = run_data.get("analise", {}) or {}
    revisao = run_data.get("revisao", {}) or {}
    confirmacoes = revisao.get("confirmacoes", {}) or {}

    resultado: dict[str, dict[str, Any]] = {}

    tree_hash = str(snapshot.get("tree_hash", ""))
    g1_ok = bool(re.fullmatch(r"[0-9a-f]{64}", tree_hash))
    resultado["G1"] = _gate(
        regras,
        "G1",
        g1_ok,
        [f"tree_hash={tree_hash}"] if g1_ok else [],
        "snapshot sem tree_hash SHA-256 válido",
    )

    inventario = analise.get("inventario") if isinstance(analise.get("inventario"), dict) else {}
    chaves = ("linguagens", "arquivos", "modulos", "dependencias", "total_arquivos")
    g2_ok = bool(analise.get("executada_em")) and all(k in inventario for k in chaves)
    evidencias_g2 = []
    if g2_ok:
        evidencias_g2 = [
            f"total_arquivos={inventario.get('total_arquivos')}",
            f"linguagens={','.join(sorted((inventario.get('linguagens') or {}).keys())) or 'nenhuma'}",
            f"dependencias={len(inventario.get('dependencias') or [])}",
        ]
    resultado["G2"] = _gate(
        regras,
        "G2",
        g2_ok,
        evidencias_g2,
        "análise/inventário não executado ou incompleto",
    )

    conf_g3 = confirmacoes.get("registros") if isinstance(confirmacoes.get("registros"), dict) else {}
    artefatos = analise.get("artefatos") if isinstance(analise.get("artefatos"), dict) else {}
    registros_revisao = revisao.get("registros") or []
    tem_artefato = any(bool(artefatos.get(k)) for k in ("requisitos", "adrs", "prompts")) or bool(registros_revisao)
    g3_ok = (
        bool(conf_g3.get("confirmado"))
        and bool(str(conf_g3.get("revisor", "")).strip())
        and bool(str(conf_g3.get("justificativa", "")).strip())
        and tem_artefato
    )
    ev_g3 = [f"revisor={conf_g3.get('revisor', '')}"] if conf_g3.get("confirmado") else []
    if tem_artefato:
        ev_g3.append(
            "artefatos="
            f"requisitos:{len(artefatos.get('requisitos') or [])},"
            f"adrs:{len(artefatos.get('adrs') or [])},"
            f"prompts:{len(artefatos.get('prompts') or [])},"
            f"registros:{len(registros_revisao)}"
        )
    pend_g3 = "confirmação humana ou registro de requisitos/ADRs/prompts ausente"
    resultado["G3"] = _gate(regras, "G3", g3_ok, ev_g3, pend_g3)

    conf_g4 = confirmacoes.get("rastreabilidade") if isinstance(confirmacoes.get("rastreabilidade"), dict) else {}
    g4_ok = (
        bool(conf_g4.get("confirmado"))
        and bool(str(conf_g4.get("revisor", "")).strip())
        and bool(str(conf_g4.get("justificativa", "")).strip())
        and "rastreabilidade" in analise
    )
    ev_g4 = (
        [
            f"revisor={conf_g4.get('revisor', '')}",
            f"itens={len(analise.get('rastreabilidade') or [])}",
        ]
        if g4_ok
        else []
    )
    resultado["G4"] = _gate(
        regras,
        "G4",
        g4_ok,
        ev_g4,
        "revisão humana da matriz de rastreabilidade não confirmada",
    )

    conf_g5 = confirmacoes.get("achados") if isinstance(confirmacoes.get("achados"), dict) else {}
    decisoes_ok, problemas = _decisoes_validas(run_data)
    g5_ok = (
        bool(conf_g5.get("confirmado"))
        and bool(str(conf_g5.get("revisor", "")).strip())
        and bool(str(conf_g5.get("justificativa", "")).strip())
        and decisoes_ok
    )
    ev_g5 = []
    if conf_g5.get("confirmado"):
        ev_g5.append(f"revisor={conf_g5.get('revisor', '')}")
    ev_g5.append(f"decisoes={len(revisao.get('decisoes') or [])}")
    ev_g5.append(f"achados={len(analise.get('achados') or [])}")
    pend_g5 = "confirmação humana ou decisão válida para todos os achados pendente"
    if problemas:
        pend_g5 += " (" + "; ".join(problemas[:5]) + ")"
    resultado["G5"] = _gate(regras, "G5", g5_ok, ev_g5, pend_g5)

    emissao = run_data.get("emissao") if isinstance(run_data.get("emissao"), dict) else {}
    gates_emissao = emissao.get("gates") if isinstance(emissao.get("gates"), dict) else {}
    g6_ok = bool(
        (gates_emissao.get("G6") or {}).get("atendido")
        and emissao.get("fingerprint")
        and emissao.get("assinatura_tipo") == "ed25519-local"
    )
    ev_g6 = (
        [
            f"fingerprint={emissao.get('fingerprint')}",
            f"certificado={emissao.get('caminho_json', '')}",
        ]
        if g6_ok
        else []
    )
    resultado["G6"] = _gate(
        regras,
        "G6",
        g6_ok,
        ev_g6,
        "certificado canônico ainda não emitido/assinado com Ed25519",
    )
    return resultado


def pendencias_gates(gates: dict[str, dict[str, Any]], *, ignorar: tuple[str, ...] = ()) -> list[str]:
    return [
        f"{gid}: {info.get('pendencia') or 'não atendido'}"
        for gid, info in gates.items()
        if gid not in ignorar and info.get("obrigatorio", True) and not info.get("atendido")
    ]


def verificar_atualizacao(url: str | None = None, *, timeout: float = 5.0) -> dict[str, Any]:
    """Consulta (somente leitura) a norma remota; falha de rede vira modo offline."""
    alvo = url or os.environ.get("MANDOS_NORMA_URL") or URL_NORMA_PADRAO
    local = versao_atual()
    cache_path = armazenamento.dados_raiz() / "norma-remota.json"
    resultado: dict[str, Any] = {"url": alvo, "local": local, "remota": "", "disponivel": False, "offline": False}
    try:
        with urllib.request.urlopen(alvo, timeout=timeout) as resp:
            dados_bytes = resp.read(1024 * 1024 + 1)
        if len(dados_bytes) > 1024 * 1024:
            raise ValueError("resposta da norma remota excede 1 MiB")
        dados = json.loads(dados_bytes.decode("utf-8"))
        if not isinstance(dados, dict):
            raise ValueError("resposta da norma remota não é um objeto JSON")
        remota = str(dados.get("versao_atual") or dados.get("versao") or "")
        versoes = dados.get("versoes") or []
        if not isinstance(versoes, list):
            versoes = []
        if not remota or not _VERSAO_RE.fullmatch(remota):
            raise ValueError("versão remota ausente ou inválida")
        versoes_validas = sorted(
            {str(v) for v in versoes if isinstance(v, str) and _VERSAO_RE.fullmatch(v)} | {remota},
            key=_chave_versao,
        )
        info = {
            "url": alvo,
            "local": local,
            "remota": remota,
            "versoes": versoes_validas,
            "disponivel": _chave_versao(remota) > _chave_versao(local),
            "offline": False,
            "consultado_em": datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
        }
        escrever_json_atomico(cache_path, info, modo=0o644)
        resultado.update(info)
        return resultado
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        resultado["offline"] = True
        resultado["erro"] = str(exc)
        if cache_path.is_file():
            try:
                cache = ler_json(cache_path)
                if isinstance(cache, dict):
                    resultado["cache"] = cache
            except (OSError, ValueError):
                pass
        return resultado
