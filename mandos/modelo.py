# SPDX-License-Identifier: MIT
"""Modelos de dados centrais do Mandos."""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .utilitarios import escrever_json_atomico, hash_json, json_canonico

LIMITACOES_PADRAO = (
    "Autodeclaração verificável da equipe: documenta o processo de revisão "
    "realizado sobre o commit indicado, sem constituir auditoria independente "
    "nem garantia de ausência de defeitos. A análise é estática e não executa "
    "o código do repositório analisado."
)


def agora_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def uuid4() -> str:
    return secrets.token_hex(16)


@dataclass
class Evidencia:
    """Um achado ou evidência registrada durante a análise."""

    id: str = ""
    tipo: str = ""
    descricao: str = ""
    arquivo: str = ""
    linha_inicial: Optional[int] = None
    linha_final: Optional[int] = None
    severidade: str = "media"  # baixa, media, alta
    evidencia_raw: str = ""
    observacoes: str = ""
    recomendacao: str = ""
    regra_id: str = ""
    regra_versao: str = ""
    origem: str = ""
    hash_arquivo: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "tipo": self.tipo,
            "descricao": self.descricao,
            "arquivo": self.arquivo,
            "linha_inicial": self.linha_inicial,
            "linha_final": self.linha_final,
            "severidade": self.severidade,
            "evidencia_raw": self.evidencia_raw,
            "observacoes": self.observacoes,
            "recomendacao": self.recomendacao,
            "regra_id": self.regra_id,
            "regra_versao": self.regra_versao,
            "origem": self.origem,
            "hash_arquivo": self.hash_arquivo,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Evidencia":
        return Evidencia(
            id=str(d.get("id", "")),
            tipo=str(d.get("tipo", "")),
            descricao=str(d.get("descricao", "")),
            arquivo=str(d.get("arquivo", "")),
            linha_inicial=d.get("linha_inicial"),
            linha_final=d.get("linha_final"),
            severidade=str(d.get("severidade", "media")),
            evidencia_raw=str(d.get("evidencia_raw", "")),
            observacoes=str(d.get("observacoes", "")),
            recomendacao=str(d.get("recomendacao", "")),
            regra_id=str(d.get("regra_id", "")),
            regra_versao=str(d.get("regra_versao", "")),
            origem=str(d.get("origem", "")),
            hash_arquivo=str(d.get("hash_arquivo", "")),
        )


DECISOES_VALIDAS = ("confirmado", "risco_aceito", "falso_positivo", "pendente")
CONFIRMACOES_VALIDAS = ("registros", "rastreabilidade", "achados")


@dataclass
class DecisaoHumana:
    """Uma decisão registrada por um revisor humano sobre um achado."""

    id: str = ""
    achado_id: str = ""
    decisao: str = "pendente"
    titulo: str = ""
    descricao: str = ""
    aceito: bool = False
    justificativa: str = ""
    timestamp: str = field(default_factory=agora_iso)
    revisor: str = ""
    severidade_ajustada: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "achado_id": self.achado_id,
            "decisao": self.decisao,
            "titulo": self.titulo,
            "descricao": self.descricao,
            "aceito": self.aceito,
            "justificativa": self.justificativa,
            "timestamp": self.timestamp,
            "revisor": self.revisor,
            "severidade_ajustada": self.severidade_ajustada,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "DecisaoHumana":
        decisao = d.get("decisao")
        if not decisao:
            decisao = "risco_aceito" if d.get("aceito") else "pendente"
        return DecisaoHumana(
            id=str(d.get("id", "")),
            achado_id=str(d.get("achado_id", "")),
            decisao=str(decisao),
            titulo=str(d.get("titulo", "")),
            descricao=str(d.get("descricao", "")),
            aceito=bool(d.get("aceito", False)),
            justificativa=str(d.get("justificativa", "")),
            timestamp=str(d.get("timestamp", agora_iso())),
            revisor=str(d.get("revisor", "")),
            severidade_ajustada=d.get("severidade_ajustada"),
        )


CAMPOS_CERTIFICADO_OBRIGATORIOS = (
    "esquema",
    "emissor",
    "revisor",
    "repo_url",
    "repo_ref",
    "commit",
    "tree_hash",
    "run_id",
    "norma_versao",
    "ferramenta_versao",
    "criado_em",
    "achados",
    "decisoes",
    "gates",
    "assinatura_tipo",
    "chave_publica_fingerprint",
    "chave_publica",
    "assinatura",
    "status",
    "validade",
    "limitacoes",
)


@dataclass
class CertificadoMandos:
    """Estrutura canônica única do certificado Mandos."""

    esquema: str = "mandos-certificado-0.1.0"
    emissor: str = "equipe"
    revisor: str = ""
    repo_url: str = ""
    repo_ref: str = "HEAD"
    commit: str = ""
    tree_hash: str = ""
    run_id: str = ""
    norma_versao: str = "0.1.0"
    ferramenta_versao: str = "0.1.0"
    criado_em: str = field(default_factory=agora_iso)
    achados: List[Dict[str, Any]] = field(default_factory=list)
    decisoes: List[Dict[str, Any]] = field(default_factory=list)
    gates: Dict[str, Any] = field(default_factory=dict)
    assinatura_tipo: str = "ed25519-local"
    chave_publica_fingerprint: str = ""
    chave_publica: str = ""
    assinatura: str = ""
    status: str = "valido"  # valido, desatualizado, revogado
    validade: str = "permanente"  # permanente, tempo-limitado
    valido_ate: str = ""
    limitacoes: str = LIMITACOES_PADRAO

    def _dados_canonicos(self) -> Dict[str, Any]:
        return {
            "esquema": self.esquema,
            "emissor": self.emissor,
            "revisor": self.revisor,
            "repo_url": self.repo_url,
            "repo_ref": self.repo_ref,
            "commit": self.commit,
            "tree_hash": self.tree_hash,
            "run_id": self.run_id,
            "norma_versao": self.norma_versao,
            "ferramenta_versao": self.ferramenta_versao,
            "criado_em": self.criado_em,
            "achados": sorted(
                self.achados, key=lambda x: (str(x.get("id", "")), str(x.get("arquivo", "")), str(x.get("tipo", "")))
            ),
            "decisoes": sorted(self.decisoes, key=lambda x: str(x.get("id", ""))),
            "gates": self.gates,
            "assinatura_tipo": self.assinatura_tipo,
            "chave_publica_fingerprint": self.chave_publica_fingerprint,
            "chave_publica": self.chave_publica,
            "status": self.status,
            "validade": self.validade,
            "valido_ate": self.valido_ate,
            "limitacoes": self.limitacoes,
        }

    def to_json_canonico(self) -> bytes:
        """JSON determinístico usado para assinatura (exclui a própria assinatura)."""
        return json_canonico(self._dados_canonicos())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "esquema": self.esquema,
            "emissor": self.emissor,
            "revisor": self.revisor,
            "repo_url": self.repo_url,
            "repo_ref": self.repo_ref,
            "commit": self.commit,
            "tree_hash": self.tree_hash,
            "run_id": self.run_id,
            "norma_versao": self.norma_versao,
            "ferramenta_versao": self.ferramenta_versao,
            "criado_em": self.criado_em,
            "achados": self.achados,
            "decisoes": self.decisoes,
            "gates": self.gates,
            "assinatura_tipo": self.assinatura_tipo,
            "chave_publica_fingerprint": self.chave_publica_fingerprint,
            "chave_publica": self.chave_publica,
            "assinatura": self.assinatura,
            "status": self.status,
            "validade": self.validade,
            "valido_ate": self.valido_ate,
            "limitacoes": self.limitacoes,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "CertificadoMandos":
        if not isinstance(d, dict):
            raise ValueError("Certificado deve ser um objeto JSON.")
        faltando = [c for c in CAMPOS_CERTIFICADO_OBRIGATORIOS if c not in d]
        if faltando:
            raise ValueError(f"Certificado inválido: campos faltando {', '.join(faltando)}")
        achados = d.get("achados", [])
        decisoes = d.get("decisoes", [])
        gates = d.get("gates", {})
        if not isinstance(achados, list) or not all(isinstance(a, dict) for a in achados):
            raise ValueError("Certificado inválido: 'achados' deve ser uma lista de objetos.")
        if not isinstance(decisoes, list) or not all(isinstance(x, dict) for x in decisoes):
            raise ValueError("Certificado inválido: 'decisoes' deve ser uma lista de objetos.")
        if not isinstance(gates, dict):
            raise ValueError("Certificado inválido: 'gates' deve ser um objeto.")
        return CertificadoMandos(
            esquema=str(d.get("esquema", "")),
            emissor=str(d.get("emissor", "")),
            revisor=str(d.get("revisor", "")),
            repo_url=str(d.get("repo_url", "")),
            repo_ref=str(d.get("repo_ref", "HEAD")),
            commit=str(d.get("commit", "")),
            tree_hash=str(d.get("tree_hash", "")),
            run_id=str(d.get("run_id", "")),
            norma_versao=str(d.get("norma_versao", "")),
            ferramenta_versao=str(d.get("ferramenta_versao", "")),
            criado_em=str(d.get("criado_em", "")),
            achados=achados,
            decisoes=decisoes,
            gates=gates,
            assinatura_tipo=str(d.get("assinatura_tipo", "")),
            chave_publica_fingerprint=str(d.get("chave_publica_fingerprint", "")),
            chave_publica=str(d.get("chave_publica", "")),
            assinatura=str(d.get("assinatura", "")),
            status=str(d.get("status", "valido")),
            validade=str(d.get("validade", "permanente")),
            valido_ate=str(d.get("valido_ate", "")),
            limitacoes=str(d.get("limitacoes", LIMITACOES_PADRAO)),
        )

    def assinar(self, chave_privada_path: Optional[str] = None) -> str:
        """Assina o JSON canônico com Ed25519, embutindo chave pública e fingerprint."""
        from . import chaves

        privada = chaves.carregar_chave_privada(chave_privada_path)
        publica = privada.public_key()
        pem = chaves.chave_publica_para_pem(publica)
        self.chave_publica = pem
        self.chave_publica_fingerprint = chaves.fingerprint_chave_publica(publica)
        self.assinatura_tipo = "ed25519-local"
        dados = self.to_json_canonico()
        self.assinatura = base64.b64encode(privada.sign(dados)).decode("ascii")
        return self.assinatura

    def verificar_assinatura(self, chave_publica_path: Optional[str] = None) -> bool:
        from . import chaves

        if not self.assinatura:
            return False
        if chave_publica_path:
            publica = chaves.carregar_chave_publica(chave_publica_path)
        elif self.chave_publica:
            publica = chaves.chave_publica_de_pem(self.chave_publica)
        else:
            raise chaves.ChaveDesconhecidaError(
                "Certificado não contém chave pública embutida; informe --chave pública.pem."
            )
        fingerprint = chaves.fingerprint_chave_publica(publica)
        if self.chave_publica_fingerprint and fingerprint != self.chave_publica_fingerprint:
            return False
        try:
            assinatura = base64.b64decode(self.assinatura, validate=True)
        except Exception:
            return False
        return chaves.verificar_assinatura(publica, self.to_json_canonico(), assinatura)


def salvar_json_atomico(caminho: str | os.PathLike[str], dados) -> None:
    """Compatibilidade: delega para utilitarios.escrever_json_atomico."""
    escrever_json_atomico(caminho, dados)
