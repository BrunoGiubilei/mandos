# SPDX-License-Identifier: MIT
"""Onde o Mandos guarda execuções, configuração e chaves locais."""

from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .utilitarios import escrever_json_atomico, ler_json


def _xdg(nome: str, padrao: str) -> Path:
    valor = os.environ.get(nome)
    if valor:
        return Path(valor).expanduser()
    return Path.home() / padrao


def dados_raiz() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share") / "mandos"


def config_raiz() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "mandos"


def runs_dir() -> Path:
    return dados_raiz() / "runs"


def chaves_dir() -> Path:
    return config_raiz() / "chaves"


def chave_privada_padrao() -> Path:
    return chaves_dir() / "privada.pem"


def chave_publica_padrao() -> Path:
    return chaves_dir() / "publica.pem"


def novo_run_id() -> str:
    agora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"run-{agora}-{secrets.token_hex(2)}"


ID_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")


def _limpar_run_id(id_: str) -> str:
    """Remove caracteres que não sejam alfanuméricos, . _ -."""
    return re.sub(r"[^A-Za-z0-9._-]", "", id_).rstrip(".-_")


def validar_run_id(run_id: str) -> str:
    """Validar e limpar um identificador de execução."""
    if not isinstance(run_id, str) or not run_id:
        raise ValueError(f"Identificador de execução inválido: {run_id!r}.")
    limpo = _limpar_run_id(run_id)
    if not limpo:
        raise ValueError(f"Identificador de execução inválido após limpeza: {run_id!r}.")
    if not ID_VALIDO.fullmatch(limpo):
        raise ValueError(f"Identificador de execução inválido após limpeza: {limpo!r}.")
    return limpo


def run_dir(run_id: str) -> Path:
    return runs_dir() / validar_run_id(run_id)


def resolver_run(identificador: str) -> str:
    """Aceita o ID completo, um prefixo único ou um caminho para run.json/pasta da run."""
    caminho = Path(identificador).expanduser()
    if caminho.is_file() and caminho.name == "run.json":
        return str(caminho.resolve())
    if caminho.is_dir() and (caminho / "run.json").is_file():
        return str((caminho / "run.json").resolve())

    validar_run_id(identificador)
    if (runs_dir() / identificador / "run.json").is_file():
        return identificador
    candidatos = [
        p.name
        for p in runs_dir().glob(f"{identificador}*")
        if p.is_dir() and (p / "run.json").is_file()
    ]
    if len(candidatos) == 1:
        return candidatos[0]
    if not candidatos:
        raise FileNotFoundError(f"Execução não encontrada: {identificador}")
    raise ValueError(f"Prefixo ambíguo: {identificador}. Candidatos: {', '.join(sorted(candidatos))}")


def caminho_run(run_id: str) -> Path:
    """Caminho absoluto do run.json de uma run (ID, prefixo ou caminho)."""
    resolvido = resolver_run(run_id)
    if os.path.sep in resolvido or resolvido.endswith("run.json"):
        return Path(resolvido)
    return runs_dir() / resolvido / "run.json"


def salvar_run(run: dict, pasta: Path | None = None) -> Path:
    """Salva a run completa em run.json de forma atômica."""
    dados = dict(run)
    rid = dados.get("run_id") or dados.get("id")
    if not rid:
        raise ValueError("Run sem run_id.")
    dados["run_id"] = rid
    if "id" in dados and "run_id" in dados:
        # mantém compatibilidade removendo chave legada
        dados.pop("id", None)
    destino_dir = Path(pasta) if pasta is not None else run_dir(str(rid))
    destino = destino_dir / "run.json"
    escrever_json_atomico(destino, dados)
    return destino


def carregar_run(run_id: str) -> dict:
    caminho = caminho_run(run_id)
    if not caminho.is_file():
        raise FileNotFoundError(f"Execução não encontrada: {run_id}")
    run = ler_json(caminho)
    if not isinstance(run, dict):
        raise ValueError(f"run.json inválido em {caminho}")
    if "run_id" not in run and "id" in run:
        run["run_id"] = run["id"]
    return run


def listar_runs() -> list[dict]:
    """Lista runs armazenadas em XDG, da mais recente para a mais antiga."""
    base = runs_dir()
    if not base.is_dir():
        return []
    achados = []
    for pasta in base.iterdir():
        if not pasta.is_dir() or pasta.name.startswith("."):
            continue
        try:
            run = ler_json(pasta / "run.json")
        except (OSError, ValueError):
            continue
        if isinstance(run, dict):
            run.setdefault("run_id", run.get("id", pasta.name))
            achados.append(run)
    achados.sort(key=lambda r: str(r.get("criado_em", "")), reverse=True)
    return achados


def selecionar_run(run_id: str | None = None) -> dict:
    """Retorna a run indicada ou, por padrão, a mais recente criada."""
    if run_id:
        return carregar_run(run_id)
    runs = listar_runs()
    if not runs:
        raise FileNotFoundError(
            "Nenhuma execução encontrada. Execute 'mandos snapshot --repo <url|caminho>' primeiro."
        )
    return runs[0]


def _merge_dict(base: dict, novo: dict) -> dict:
    resultado = dict(base)
    for chave, valor in novo.items():
        if isinstance(valor, dict) and isinstance(resultado.get(chave), dict):
            resultado[chave] = _merge_dict(resultado[chave], valor)
        else:
            resultado[chave] = valor
    return resultado


def atualizar_run(
    run_id: str,
    atualizacoes: dict[str, Any],
    evento: dict[str, Any] | None = None,
) -> dict:
    """Atualiza campos da run preservando os demais metadados e histórico."""
    caminho = caminho_run(run_id)
    run = carregar_run(str(caminho))
    for campo, valor in atualizacoes.items():
        if isinstance(valor, dict) and not valor:
            # dicionário vazio é um pedido explícito de limpeza (ex.: invalidar emissão)
            run[campo] = {}
        elif isinstance(valor, dict) and isinstance(run.get(campo), dict):
            run[campo] = _merge_dict(run[campo], valor)
        else:
            run[campo] = valor
    if evento:
        hist = list(run.get("historico", []))
        hist.append(evento)
        run["historico"] = hist
    salvar_run(run, caminho.parent)
    return run


def novo_evento(tipo: str, detalhes: dict | None = None) -> dict:
    return {
        "tipo": tipo,
        "em": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "detalhes": detalhes or {},
    }
