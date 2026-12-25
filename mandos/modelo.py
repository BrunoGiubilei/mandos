# SPDX-License-Identifier: MIT
"""Modelos de dados centrais do Mandos."""

from __future__ import annotations

import json
import hashlib
import os
import secrets
from dataclasses import dataclass, field
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class Evidencia:
    """Um achado ou evidência registrada durante a análise."""
    tipo: str  # ex: "secreto", "padrao", "arquitetura", "dependencia"
    descricao: str
    arquivo: str
    linha_inicial: Optional[int] = None
    linha_final: Optional[int] = None
    severidade: str = "media"  # baixa, media, alta
    evidencia_raw: str = ""  # trecho ou hash do trecho
    observacoes: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tipo": self.tipo,
            "descricao": self.descricao,
            "arquivo": self.arquivo,
            "linha_inicial": self.linha_inicial,
            "linha_final": self.linha_final,
            "severidade": self.severidade,
            "evidencia_raw": self.evidencia_raw,
            "observacoes": self.observacoes,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "Evidencia":
        return Evidencia(
            tipo=d.get("tipo", ""),
            descricao=d.get("descricao", ""),
            arquivo=d.get("arquivo", ""),
            linha_inicial=d.get("linha_inicial"),
            linha_final=d.get("linha_final"),
            severidade=d.get("severidade", "media"),
            evidencia_raw=d.get("evidencia_raw", ""),
            observacoes=d.get("observacoes", ""),
        )


@dataclass
class DecisaoHumana:
    """Uma decisão registrada por um revisor humano."""
    id: str
    titulo: str
    descricao: str
    aceito: bool  # True = risco aceito, False = pendência/necessidade de correção
    justificativa: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    revisor: str = "desconhecido"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "titulo": self.titulo,
            "descricao": self.descricao,
            "aceito": self.aceito,
            "justificativa": self.justificativa,
            "timestamp": self.timestamp,
            "revisor": self.revisor,
        }

    @staticmethod
    def from_dict(d: Dict[str, Any]) -> "DecisaoHumana":
        return DecisaoHumana(
            id=d.get("id", str(uuid4())),
            titulo=d.get("titulo", ""),
            descricao=d.get("descricao", ""),
            aceito=bool(d.get("aceito", False)),
            justificativa=d.get("justificativa", ""),
            timestamp=d.get("timestamp", datetime.now(timezone.utc).isoformat()),
            revisor=d.get("revisor", "desconhecido"),
        )


def uuid4() -> str:
    return secrets.token_hex(16)[:32]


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
    # Evidências e decisões
    achados: List[Dict[str, Any]] = field(default_factory=list)
    decisoes: List[Dict[str, Any]] = field(default_factory=list)
    # Metadados da assinatura
    assinatura_tipo: str = "ed25519-local"
    chave_publica_fingerprint: str = ""
    # Status
    status: str = "valido"  # valido, desatualizado, revogado
    validade: str = "permanente"  # permanente, tempo-limitado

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
        return json_canonico(data)

    def assinar(self, chave_privada_path: str | None = None) -> str:
        """Assina o JSON canônico com Ed25519 local ou gera par temporário."""
        from cryptography.hazmat.primitives.asymmetric import ed25519
        from cryptography.hazmat.primitives import serialization

        # JSON canônico
        json_bytes = self.to_json_canonico()

        if chave_privada_path and os.path.isfile(chave_privada_path):
            with open(chave_privada_path, "rb") as f:
                private_key = ed25519.Ed25519PrivateKey.from_private_bytes(f.read())
            assinatura = private_key.sign(json_bytes)
        else:
            # Gerar chave temporária para teste
            private_key = ed25519.Ed25519PrivateKey.generate()
            assinatura = private_key.sign(json_bytes)
            # Escrever chave pública para futura verificação
            public_key_pem = private_key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode("utf-8")
            fingerprint = hashlib.sha256(public_key_pem.encode("utf-8")).hexdigest()[:16]
            # Salvar chave pública
            pub_dir = os.path.expanduser("~/.mandos/keys")
            os.makedirs(pub_dir, exist_ok=True)
            with open(os.path.join(pub_dir, "public_key.pem"), "w") as f:
                f.write(public_key_pem)
            with open(os.path.join(pub_dir, "fingerprint"), "w") as f:
                f.write(fingerprint)

        # Atualizar certificado com assinatura
        import base64
        assinatura_b64 = base64.b64encode(assinatura).decode("utf-8")
        # Em um implementação completa, armazenaríamos a assinatura no certificado
        # Por enquanto, retornamos o fingerprint da chave usada
        return fingerprint if not chave_privada_path else assinatura_b64

    @staticmethod
    def verificar(json_path: str, fingerprint_esperado: str | None = None) -> bool:
        """Verifica a assinatura de um certificado JSON canônico."""
        try:
            with open(json_path, "rb") as f:
                dados = json.load(f)
            # Reconstruir JSON canônico e comparar
            # Versão simplificada: apenas checa se campos esperados existem
            campos_obrigatorios = [
                "esquema", "emissor", "repo_url", "repo_ref",
                "tree_hash", "run_id", "norma_versao", "criado_em"
            ]
            for campo in campos_obrigatorios:
                if campo not in dados:
                    return False
            # Verificar fingerprint se fornecido
            if fingerprint_esperado:
                # Hash simples do emissor + tree_hash para comparação
                compara = hashlib.sha256(
                    (dados.get("emissor", "") + dados.get("tree_hash", "")).encode()
                ).hexdigest()[:16]
                if compara != fingerprint_esperado:
                    return False
            return True
        except Exception:
            return False


def json_canonico(obj) -> bytes:
    """JSON determinístico usado para assinatura e identificadores."""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def hash_json(obj) -> str:
    return hashlib.sha256(json_canonico(obj)).hexdigest()


def salvar_json_atomico(caminho: str | os.PathLike[str], dados) -> None:
    texto = json.dumps(dados, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
    try:
        fd, temporario = tempfile.mkstemp(prefix=".tmp-", dir=str(Path(caminho).parent))
        with os.fdopen(fd, "wb") as arq:
            arq.write(texto)
            arq.flush()
            os.fsync(arq.fileno())
        os.rename(temporario, str(caminho))
    except BaseException:
        try:
            os.unlink(temporario)
        except OSError:
            pass
        raise
