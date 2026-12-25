# SPDX-License-Identifier: MIT
"""Leitura segura e somente leitura de árvores de snapshot."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

DIRETORIOS_IGNORADOS = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        "dist",
        "build",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
    }
)

LIMITE_TEXTO_PADRAO = 2 * 1024 * 1024  # 2 MiB


def iterar_arquivos(
    raiz: str | Path,
    *,
    pular_ignorados: bool = True,
) -> Iterator[tuple[str, Path]]:
    """Itera arquivos (inclusive symlinks) sem seguir links, em ordem determinística."""
    base = Path(raiz)
    if not base.is_dir():
        return
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        if pular_ignorados:
            dirnames[:] = sorted(d for d in dirnames if d not in DIRETORIOS_IGNORADOS)
        else:
            dirnames[:] = sorted(d for d in dirnames if d != ".git")
        for nome in sorted(filenames):
            if nome == ".git":
                continue
            caminho = Path(dirpath) / nome
            try:
                rel = caminho.relative_to(base).as_posix()
            except ValueError:
                continue
            yield rel, caminho


def ler_texto_seguro(
    caminho: Path,
    *,
    limite_bytes: int = LIMITE_TEXTO_PADRAO,
) -> str | None:
    """Lê arquivo regular de texto sem seguir symlinks; retorna None se binário/grande/symlink."""
    try:
        if caminho.is_symlink() or not caminho.is_file():
            return None
        if caminho.stat().st_size > limite_bytes:
            return None
        dados = caminho.read_bytes()
    except OSError:
        return None
    if b"\x00" in dados[:4096]:
        return None
    return dados.decode("utf-8", errors="replace")


def esta_dentro(caminho: str | Path, raiz: str | Path) -> bool:
    """Verifica se o caminho resolvido (sem seguir o último link) está dentro da raiz."""
    try:
        raiz_res = Path(raiz).resolve()
        alvo = Path(caminho).resolve()
        alvo.relative_to(raiz_res)
        return True
    except (ValueError, OSError):
        return False
