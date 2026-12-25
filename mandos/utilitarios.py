# SPDX-License-Identifier: MIT
"""Funções pequenas compartilhadas entre os módulos do Mandos."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


def agora_iso() -> str:
    """Data e hora UTC em formato ISO 8601."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def sha256_arquivo(caminho: str | os.PathLike[str], bloco: int = 1024 * 1024) -> str:
    resumo = hashlib.sha256()
    with open(caminho, "rb") as arq:
        while parte := arq.read(bloco):
            resumo.update(parte)
    return resumo.hexdigest()


def json_canonico(obj) -> bytes:
    """JSON determinístico usado para assinatura e identificadores."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def hash_json(obj) -> str:
    return sha256_bytes(json_canonico(obj))


def escrever_bytes_atomico(caminho: str | os.PathLike[str], dados: bytes, modo: int = 0o600) -> None:
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, temporario = tempfile.mkstemp(prefix=".tmp-", dir=destino.parent)
    try:
        os.fchmod(fd, modo)
        with os.fdopen(fd, "wb") as arq:
            arq.write(dados)
            arq.flush()
            os.fsync(arq.fileno())
        os.replace(temporario, destino)
    except BaseException:
        try:
            os.unlink(temporario)
        except OSError:
            pass
        raise


def escrever_json_atomico(caminho: str | os.PathLike[str], dados, modo: int = 0o600) -> None:
    texto = json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    escrever_bytes_atomico(caminho, texto, modo=modo)


def ler_json(caminho: str | os.PathLike[str]):
    with open(caminho, encoding="utf-8") as arq:
        return json.load(arq)


def rel_posix(caminho: str | os.PathLike[str], base: str | os.PathLike[str]) -> str:
    return Path(caminho).relative_to(base).as_posix()


def normalizar_relativo(texto: str) -> str:
    """Valida um caminho relativo de escopo e devolve a forma POSIX limpa."""
    if not isinstance(texto, str) or not texto.strip():
        raise ValueError("Caminho de escopo vazio.")
    if "\x00" in texto:
        raise ValueError("Caminho de escopo inválido.")
    bruto = texto.strip().replace("\\", "/")
    if bruto.startswith("/") or re.match(r"^[A-Za-z]:/", bruto):
        raise ValueError(f"Use caminhos relativos no escopo: {texto!r}.")
    partes = []
    for parte in bruto.split("/"):
        if parte in ("", "."):
            continue
        if parte == "..":
            raise ValueError(f"O escopo não pode sair do repositório: {texto!r}.")
        partes.append(parte)
    if not partes:
        return "."
    return "/".join(partes)


def slug(texto: str, tamanho: int = 60) -> str:
    normal = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    normal = re.sub(r"[^A-Za-z0-9._-]+", "-", normal).strip(".-_")
    return (normal or "projeto")[:tamanho]


def truncar(texto: str, limite: int = 200) -> str:
    texto = " ".join(str(texto).replace("\x00", "").split())
    if len(texto) <= limite:
        return texto
    return texto[: limite - 1].rstrip() + "…"


def redigir_linha(linha: str, inicio: int | None = None, fim: int | None = None) -> str:
    """Mostra uma linha de evidência sem expor um trecho sensível."""
    limpa = linha.strip().replace("\x00", "")
    if inicio is None or fim is None or inicio < 0 or fim < inicio:
        return truncar(limpa, 240)
    return truncar(limpa[:inicio] + "[REDIGIDO]" + limpa[fim:], 240)


def rodar(
    comando: list[str],
    *,
    cwd: str | os.PathLike[str] | None = None,
    env: dict[str, str] | None = None,
    entrada: bytes | str | None = None,
    tempo: int | float | None = 300,
) -> subprocess.CompletedProcess[str]:
    """Executa um comando externo com captura de texto e sem shell."""
    if isinstance(entrada, str):
        entrada = entrada.encode("utf-8")
    return subprocess.run(
        comando,
        cwd=cwd,
        env=env,
        input=entrada,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=tempo,
        check=False,
    )
