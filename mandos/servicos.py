# SPDX-License-Identifier: MIT
"""Operações de alto nível compartilhadas entre CLI e interface gráfica."""

from __future__ import annotations

from pathlib import Path

from . import armazenamento, normas
from .core import Mandos
from .modelo import CertificadoMandos


def resolver_pdf_path(run_ident: str, output: str | None, pdf: str | None) -> str | None:
    """Resolve o destino do PDF conforme a convenção da CLI/GUI.

    ``pdf`` None desativa o PDF; string vazia usa o destino padrão (ao lado do
    JSON ou do certificado da run); qualquer outro valor é um caminho explícito.
    """
    if pdf is None:
        return None
    if pdf == "":
        if output:
            return str(Path(output).with_suffix(".pdf"))
        return str(armazenamento.caminho_run(run_ident).parent / "certificado-mandos.pdf")
    return str(Path(pdf).expanduser())


def emitir_run(
    identificador: str | None = None,
    *,
    emissor: str = "equipe",
    output: str | None = None,
    pdf: str | None = None,
    chave: str | None = None,
    norma: str | None = None,
) -> tuple[CertificadoMandos, Path, Path | None]:
    """Emite certificado JSON (e PDF opcional) para a run indicada."""
    run = armazenamento.selecionar_run(identificador)
    run_ident = identificador or str(run.get("run_id") or "")
    if not run_ident:
        raise ValueError("run_id não determinado.")
    versao = norma or str(run.get("norma_versao") or normas.versao_atual())
    mandos = Mandos(norma_versao=versao, run_id=run_ident)
    pdf_path = resolver_pdf_path(run_ident, output, pdf)
    return mandos.emitir(
        emissor=emissor,
        caminho_saida=output,
        chave_privada=chave,
        pdf_path=pdf_path,
    )


def reemitir_run(
    run_id: str,
    *,
    norma: str | None = None,
    chave: str | None = None,
    output: str | None = None,
) -> tuple[CertificadoMandos, Path, Path | None]:
    """Reemite o certificado de uma run sob a versão de norma indicada."""
    run = armazenamento.selecionar_run(run_id)
    rid = str(run.get("run_id") or run_id)
    versao = normas.resolver_versao(norma)
    emissor = str((run.get("emissao") or {}).get("emissor") or "equipe")
    if output is None:
        saida = str(armazenamento.caminho_run(rid).parent / f"certificado-mandos-{versao}.json")
    else:
        saida = str(Path(output).expanduser())
    return emitir_run(rid, emissor=emissor, output=saida, chave=chave, norma=versao)


def caminho_certificado_da_run(run_id: str, run: dict | None = None) -> Path:
    """Localiza o certificado JSON mais recente associado à run."""
    dados = run if run is not None else armazenamento.carregar_run(run_id)
    emissao = dados.get("emissao") or {}
    registrado = str(emissao.get("caminho_json") or "")
    if registrado and Path(registrado).expanduser().is_file():
        return Path(registrado).expanduser()
    base = armazenamento.caminho_run(run_id).parent / "certificado-mandos.json"
    if base.is_file():
        return base
    snap_dir = str((dados.get("snapshot") or {}).get("snapshot_dir") or "")
    if snap_dir:
        alternativo = Path(snap_dir) / "certificado-mandos.json"
        if alternativo.is_file():
            return alternativo
    return base
