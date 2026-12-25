# SPDX-License-Identifier: MIT
"""Núcleo do Mandos - classe Mandos e funções auxiliares usadas por CLI e papéis."""

from __future__ import annotations

import json
import os
import base64
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class CertificadoMandos:
    """Estrutura canônica do certificado Mandos."""
    esquema: str = "mandos-certificado-0.1.0"
    emissor: str = "equipe"  # "equipe" ou nome do revisor
    repo_url: str = ""
    repo_ref: str = "HEAD"
    tree_hash: str = ""
    run_id: str = ""
    norma_versao: str = "0.1.0"
    criado_em: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    achados: List[Dict[str, Any]] = field(default_factory=list)
    decisoes: List[Dict[str, Any]] = field(default_factory=list)
    assinatura_tipo: str = "hash-sha256-local"
    chave_publica_fingerprint: str = ""
    status: str = "valido"  # valido, desatualizado, revogado
    validade: str = "permanente"  # permanente, tempo-limitado

    def to_dict(self) -> Dict[str, Any]:
        """Converte para dicionário Python."""
        return {k: v for k, v in self.__dict__.items()}

    def to_json_canonico(self) -> bytes:
        """JSON determinístico para assinatura/verificação."""
        data = {
            "esquema": self.esquema,
            "emissor": self.emissor,
            "repo_url": self.repo_url,
            "repo_ref": self.repo_ref,
            "tree_hash": self.tree_hash,
            "run_id": self.run_id,
            "norma_versao": self.norma_versao,
            "criado_em": self.criado_em,
            "achados": sorted(self.achados, key=lambda x: (x.get("arquivo", ""), x.get("tipo", ""))),
            "decisoes": sorted(self.decisoes, key=lambda x: x.get("id", "")),
            "assinatura_tipo": self.assinatura_tipo,
            "chave_publica_fingerprint": self.chave_publica_fingerprint,
            "status": self.status,
            "validade": self.validade,
        }
        return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def to_json_canonico(self) -> bytes:
        """JSON determinístico para assinatura."""
        data = {
            "esquema": self.esquema,
            "emissor": self.emissor,
            "repo_url": self.repo_url,
            "repo_ref": self.repo_ref,
            "tree_hash": self.tree_hash,
            "run_id": self.run_id,
            "norma_versao": self.norma_versao,
            "criado_em": self.criado_em,
            "achados": sorted(self.achados, key=lambda x: (x.get("arquivo", ""), x.get("tipo", ""))),
            "decisoes": sorted(self.decisoes, key=lambda x: x.get("id", "")),
            "assinatura_tipo": self.assinatura_tipo,
            "chave_publica_fingerprint": self.chave_publica_fingerprint,
            "status": self.status,
            "validade": self.validade,
        }
        return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def assinar(self, chave_privada_path: str | None = None) -> tuple[str, str]:
        """Gera fingerprint determinístico do certificado para verificação.

        No MVP, a assinatura é um hash SHA-256 do JSON canônico,
        substituindo a assinatura Ed25519 que exigiria chave gerenciada.
        Retorna (hash_canonico_b64, fingerprint).
        """
        import base64
        json_bytes = self.to_json_canonico()
        hash_deterministico = hashlib.sha256(json_bytes).hexdigest()
        fingerprint = hash_deterministico[:16]
        # "Assinatura" é o hash base64 do JSON canônico
        assinatura_b64 = base64.b64encode(hash_deterministico.encode("utf-8")).decode("utf-8")
        return assinatura_b64, fingerprint

    @staticmethod
    def verificar(json_path: str) -> bool:
        """Verifica se um certificado JSON tem os campos obrigatórios."""
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                dados = json.load(f)
            required = ["esquema", "emissor", "repo_url", "repo_ref",
                        "tree_hash", "run_id", "norma_versao"]
            return all(campo in dados for campo in required)
        except Exception:
            return False


class Mandos:
    """O Selo - aplica normas e emite/verifica certificados."""

    def __init__(self, norma_versao: str = "0.1.0", run_id: str | None = None):
        self.norma_versao = norma_versao
        self.run_id = run_id or self._gerar_run_id()
        self.gates_cumpridos: dict = {}
        self.achados_globais: list = []
        self.decisoes_globais: list = []

    def _gerar_run_id(self) -> str:
        import secrets
        from datetime import datetime
        ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        return f"mandos-{ts}-{secrets.token_hex(2)}"

    def avaliar_gates(self, aulë: Any, vaire: Any, oromë: Any) -> dict:
        """Verifica se gates da norma foram atendidos."""
        # Versão simplificada: checar dados mínimos do run_id
        self.gates_cumpridos = {
            "G1": bool(aulë and aulë.inventario.get("tree_hash")),
            "G2": bool(aulë and aulë.inventario.get("linguagens")),
            "G3": bool(vaire and vaire.matriz_rastreabilidade),
            "G4": (vaire and len(vaire.decisoes)) > 0,
            "G5": bool(aulë and aulë.achados),
            "G6": True,
        }
        return self.gates_cumpridos

    def gerar_certificado(self, emissor: str = "equipe", run_data: dict | None = None) -> CertificadoMandos:
        """Gerar certificado a partir de dados de run."""
        if run_data is None:
            from .armazenamento import carregar_run
            run_data = carregar_run(self.run_id)

        tree_hash = run_data.get("tree_hash", "")
        repo_url = run_data.get("repo", "")
        ref = run_data.get("ref", "HEAD")

        cert = CertificadoMandos(
            emissor=emissor,
            repo_url=repo_url,
            repo_ref=ref,
            tree_hash=tree_hash,
            run_id=self.run_id,
            norma_versao=self.norma_versao,
            status="valido",
        )

        # Preencher achados/decisiões a partir do run_data se houver
        if run_data:
            cert.achados = run_data.get("achados_construtor", [])
            # decisões vêm da revisão humana - simplificado por enquanto

        return cert

    def assinar_certificado(
        self, cert: CertificadoMandos, chave_privada_path: str | None = None
    ) -> tuple[CertificadoMandos, str]:
        """Assinar certificado e retornar fingerprint."""
        assinatura_b64, fingerprint = cert.assinar(chave_privada_path=chave_privada_path)
        cert.chave_publica_fingerprint = fingerprint
        return cert, fingerprint

    def emitir(
        self,
        emissor: str = "equipe",
        caminho_saida: str | None = None,
        chave_privada: str | None = None,
    ) -> tuple[CertificadoMandos, str]:
        """Fluxo completo: gerar e assinar certificado."""
        cert = self.gerar_certificado(emissor=emissor)
        cert_assinado, fingerprint = self.assinar_certificado(cert, chave_privada=chave_privada)

        if caminho_saida:
            from .utilitarios import escrever_json_atomico
            escrever_json_atomico(caminho_saida, cert_assinado.to_dict())
            # Tentar gerar PDF
            try:
                from .core_pdf import gerar_pdf
                pdf_path = caminho_saida.replace(".json", ".pdf")
                gerar_pdf(cert_assinado, pdf_path)
            except ImportError:
                pass

        return cert_assinado, fingerprint

    def verificar_certificado(self, json_path: str) -> bool:
        """Verificar certificado salvo."""
        return CertificadoMandos.verificar(json_path)
