# SPDX-License-Identifier: MIT
"""Onde o Mandos guarda execuções, configuração e chaves locais."""

from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path




def _xdg(nome: str, padrao: str) -> Path:
    valor = os.environ.get(nome)
    if valor:
        return Path(valor).expanduser()
    return Path.home() / padrao


def dados_raiz() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share") / "mandos"


def config_raiz() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "mandos"


from .utilitarios import ler_json, escrever_json_atomico

def runs_dir() -> Path:
    return dados_raiz() / "runs"


def chaves_dir() -> Path:
    return config_raiz() / "chaves"


def chave_padrao() -> Path:
    return chaves_dir() / "default"


def novo_run_id() -> str:
    agora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"{agora}-{secrets.token_hex(2)}"


ID_VALIDO = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
# Substituir caracteres inválidos no run_id
def _limpar_run_id(id_: str) -> str:
    """Remove caracteres que não sejam alfanuméricos, . _ -."""
    return re.sub(r"[^A-Za-z0-9._-]", "", id_).rstrip(".-_")


def validar_run_id(run_id: str) -> str:
    """Validar e opcionalmente limpar um identificador de execução."""
    if not isinstance(run_id, str) or not run_id:
        raise ValueError(f"Identificador de execução inválido: {run_id!r}.")
    # Limpar caracteres inválidos e validar
    limpo = _limpar_run_id(run_id)
    if not limpo:
        raise ValueError(f"Identificador de execução inválido após limpeza: {run_id!r}.")
    # Verificar que sobrou algo significativo
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}", limpo):
        # Aceitar também IDs que começam com número após limpeza
        if not re.fullmatch(r"[0-9][A-Za-z0-9._-]{0,120}", limpo):
            raise ValueError(f"Identificador de execução inválido após limpeza: {limpo!r}.")
    return limpo


def run_dir(run_id: str) -> Path:
    return runs_dir() / validar_run_id(run_id)


def salvar_run(run: dict, pasta: Path | None = None) -> Path:
    from .utilitarios import ler_json, escrever_json_atomico

    destino = (pasta or run_dir(run["id"])) / "run.json"
    escrever_json_atomico(destino, run)
    return destino


def carregar_run(run_id: str) -> dict:
    caminho = run_dir(run_id) / "run.json"
    if not caminho.is_file():
        raise FileNotFoundError(f"Execução não encontrada: {run_id}")
    return ler_json(caminho)


def listar_runs() -> list[dict]:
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
        achados.append(run)
    achados.sort(key=lambda r: r.get("criado_em", ""), reverse=True)
    return achados


def resolver_run(identificador: str) -> str:
    """Aceita o ID completo ou um prefixo único."""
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
