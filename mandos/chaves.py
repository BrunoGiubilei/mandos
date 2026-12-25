# SPDX-License-Identifier: MIT
"""Geração, carregamento e uso de chaves Ed25519 locais."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import Any

from . import armazenamento
from .utilitarios import escrever_bytes_atomico


class ChaveDesconhecidaError(Exception):
    """Chave pública não encontrada ou não informada."""


def _ed25519():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ed25519
    except ImportError as exc:  # pragma: no cover - dependência declarada
        raise RuntimeError(
            "A dependência 'cryptography' é necessária para chaves/assinaturas Ed25519. "
            "Instale com: pip install cryptography"
        ) from exc
    return ed25519, serialization


def fingerprint_chave_publica(chave_publica: Any) -> str:
    """SHA-256 (hex) da chave pública em DER SubjectPublicKeyInfo."""
    _, serialization = _ed25519()
    der = chave_publica.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return hashlib.sha256(der).hexdigest()


def chave_publica_para_pem(chave_publica: Any) -> str:
    _, serialization = _ed25519()
    return chave_publica.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")


def chave_publica_de_pem(pem: str) -> Any:
    ed25519, serialization = _ed25519()
    dados = pem.encode("utf-8") if isinstance(pem, str) else pem
    try:
        chave = serialization.load_pem_public_key(dados)
    except Exception as exc:
        raise ValueError(f"Chave pública PEM inválida: {exc}") from exc
    if not isinstance(chave, ed25519.Ed25519PublicKey):
        raise ValueError("A chave pública informada não é Ed25519.")
    return chave


def gerar_par(
    output_dir: str | Path | None = None,
    *,
    forcar: bool = False,
) -> dict[str, str]:
    """Gera par Ed25519 em privada.pem (0600)/publica.pem/fingerprint."""
    ed25519, serialization = _ed25519()
    diretorio = Path(output_dir).expanduser() if output_dir else armazenamento.chaves_dir()
    diretorio.mkdir(parents=True, exist_ok=True, mode=0o700)
    privada_path = diretorio / "privada.pem"
    publica_path = diretorio / "publica.pem"
    fingerprint_path = diretorio / "fingerprint"

    if not forcar and (privada_path.exists() or publica_path.exists()):
        raise FileExistsError(
            f"Já existe chave em {diretorio}. Use --forcar para sobrescrever (cuidado: "
            "certificados anteriores podem ficar sem chave privada correspondente)."
        )

    privada = ed25519.Ed25519PrivateKey.generate()
    publica = privada.public_key()
    priv_pem = privada.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    pub_pem = chave_publica_para_pem(publica).encode("ascii")
    fingerprint = fingerprint_chave_publica(publica)

    escrever_bytes_atomico(privada_path, priv_pem, modo=0o600)
    escrever_bytes_atomico(publica_path, pub_pem, modo=0o644)
    escrever_bytes_atomico(fingerprint_path, (fingerprint + "\n").encode("ascii"), modo=0o644)
    return {
        "diretorio": str(diretorio),
        "caminho_privada": str(privada_path),
        "caminho_publica": str(publica_path),
        "fingerprint": fingerprint,
    }


def listar_chaves(output_dir: str | Path | None = None) -> list[dict[str, str]]:
    diretorio = Path(output_dir).expanduser() if output_dir else armazenamento.chaves_dir()
    if not diretorio.is_dir():
        return []
    resultado = []
    for privada in sorted(diretorio.glob("*.pem")):
        if privada.name == "publica.pem" or "publica" in privada.name or "public" in privada.name:
            continue
        nome_publica = "publica.pem" if privada.name == "privada.pem" else privada.name.replace("privada", "publica")
        publica = diretorio / nome_publica
        info = {
            "caminho_privada": str(privada),
            "caminho_publica": str(publica) if publica.exists() else "",
            "fingerprint": "",
        }
        if publica.is_file():
            try:
                info["fingerprint"] = fingerprint_chave_publica(
                    carregar_chave_publica(publica)
                )
            except (ValueError, OSError):
                pass
        resultado.append(info)
    return resultado


def carregar_chave_privada(caminho: str | Path | None = None) -> Any:
    ed25519, serialization = _ed25519()
    p = Path(caminho).expanduser() if caminho else armazenamento.chave_privada_padrao()
    if not p.is_file():
        raise FileNotFoundError(
            f"Chave privada não encontrada em {p}. "
            "Execute 'mandos chave gerar' ou informe --chave <privada.pem>."
        )
    try:
        chave = serialization.load_pem_private_key(p.read_bytes(), password=None)
    except Exception as exc:
        raise ValueError(f"Chave privada inválida em {p}: {exc}") from exc
    if not isinstance(chave, ed25519.Ed25519PrivateKey):
        raise ValueError(f"A chave privada em {p} não é Ed25519.")
    return chave


def carregar_chave_publica(caminho: str | Path | None = None, *, pem: str | None = None) -> Any:
    if pem:
        return chave_publica_de_pem(pem)
    p = Path(caminho).expanduser() if caminho else armazenamento.chave_publica_padrao()
    if not p.is_file():
        raise ChaveDesconhecidaError(
            f"Chave pública não encontrada em {p}. Informe --chave <publica.pem>."
        )
    return chave_publica_de_pem(p.read_text(encoding="ascii"))


def verificar_assinatura(chave_publica: Any, dados: bytes, assinatura: bytes) -> bool:
    try:
        chave_publica.verify(assinatura, dados)
        return True
    except Exception:
        return False


def assinar_dados(chave_privada: Any, dados: bytes) -> str:
    return base64.b64encode(chave_privada.sign(dados)).decode("ascii")
