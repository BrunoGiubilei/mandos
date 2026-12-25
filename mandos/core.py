# SPDX-License-Identifier: MIT
"""Núcleo do Mandos — o selo: certificado, assinatura, emissão e verificação."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import armazenamento, chaves, normas
from .modelo import CAMPOS_CERTIFICADO_OBRIGATORIOS, CertificadoMandos, LIMITACOES_PADRAO, agora_iso
from .utilitarios import escrever_json_atomico
from .versao import ESQUEMA_CERTIFICADO, VERSAO


class Mandos:
    """O Selo — aplica a norma e emite/verifica certificados."""

    def __init__(self, norma_versao: str | None = None, run_id: str | None = None):
        self.norma_versao = normas.resolver_versao(norma_versao)
        self.run_id = run_id

    def gerar_certificado(
        self,
        emissor: str = "equipe",
        run_data: dict | None = None,
        *,
        gates: dict[str, Any] | None = None,
    ) -> CertificadoMandos:
        if run_data is None:
            if not self.run_id:
                raise ValueError("run_id não informado para gerar certificado.")
            run_data = armazenamento.carregar_run(self.run_id)
        snapshot = run_data.get("snapshot") or {}
        analise = run_data.get("analise") or {}
        revisao = run_data.get("revisao") or {}
        gates_final = gates if gates is not None else normas.avaliar_gates(run_data, self.norma_versao)
        return CertificadoMandos(
            esquema=ESQUEMA_CERTIFICADO,
            emissor=emissor or "equipe",
            revisor=str(revisao.get("revisor", "")),
            repo_url=str(snapshot.get("repo_url", "")),
            repo_ref=str(snapshot.get("ref", "HEAD")),
            commit=str(snapshot.get("commit", "")),
            tree_hash=str(snapshot.get("tree_hash", "")),
            run_id=str(run_data.get("run_id") or self.run_id or ""),
            norma_versao=self.norma_versao,
            ferramenta_versao=VERSAO,
            achados=list(analise.get("achados") or []),
            decisoes=list(revisao.get("decisoes") or []),
            gates=gates_final,
            assinatura_tipo="ed25519-local",
            status="valido",
            validade="permanente",
            limitacoes=LIMITACOES_PADRAO,
        )

    def assinar_certificado(
        self, cert: CertificadoMandos, chave_privada_path: str | None = None
    ) -> tuple[CertificadoMandos, str]:
        cert.assinar(chave_privada_path)
        return cert, cert.chave_publica_fingerprint

    def _gates_com_g6(self, gates: dict[str, Any]) -> dict[str, Any]:
        resultado = dict(gates)
        regras = normas.carregar_regras(self.norma_versao)
        g6_info = (regras.get("gates") or {}).get("G6", {})
        resultado["G6"] = {
            "obrigatorio": bool(g6_info.get("obrigatorio", True)),
            "descricao": g6_info.get("descricao", ""),
            "atendido": True,
            "evidencias": ["assinatura_tipo=ed25519-local"],
            "pendencia": "",
        }
        return resultado

    def emitir(
        self,
        emissor: str = "equipe",
        caminho_saida: str | None = None,
        chave_privada: str | None = None,
        pdf_path: str | None = None,
    ) -> tuple[CertificadoMandos, Path, Path | None]:
        if not self.run_id:
            raise ValueError("run_id obrigatório para emitir certificado.")
        run_data = armazenamento.carregar_run(self.run_id)
        gates = normas.avaliar_gates(run_data, self.norma_versao)
        pendencias = normas.pendencias_gates(gates, ignorar=("G6",))
        if pendencias:
            raise ValueError(
                "Emissão bloqueada: gates obrigatórios não atendidos: " + "; ".join(pendencias)
            )
        gates_emit = self._gates_com_g6(gates)
        cert = self.gerar_certificado(emissor=emissor, run_data=run_data, gates=gates_emit)
        cert.assinar(chave_privada)

        destino = (
            Path(caminho_saida).expanduser()
            if caminho_saida
            else armazenamento.caminho_run(self.run_id).parent / "certificado-mandos.json"
        )
        pdf_dest = Path(pdf_path).expanduser() if pdf_path else None
        if pdf_dest:
            from .pdf import gerar_pdf

            gerar_pdf(cert, pdf_dest)
        escrever_json_atomico(destino, cert.to_dict())

        emissao = {
            "emitido_em": agora_iso(),
            "emissor": cert.emissor,
            "revisor": cert.revisor,
            "norma_versao": cert.norma_versao,
            "ferramenta_versao": cert.ferramenta_versao,
            "esquema": cert.esquema,
            "caminho_json": str(destino),
            "caminho_pdf": str(pdf_dest) if pdf_dest else "",
            "fingerprint": cert.chave_publica_fingerprint,
            "assinatura_tipo": cert.assinatura_tipo,
            "gates": gates_emit,
            "tree_hash": cert.tree_hash,
            "commit": cert.commit,
            "run_id": cert.run_id,
        }
        atualizacoes: dict[str, Any] = {"emissao": emissao, "revisao": {"gates": gates_emit}}
        if run_data.get("emissao"):
            anteriores = list(run_data.get("emissoes_anteriores") or [])
            anteriores.append(run_data["emissao"])
            atualizacoes["emissoes_anteriores"] = anteriores
        armazenamento.atualizar_run(
            self.run_id,
            atualizacoes,
            evento=armazenamento.novo_evento(
                "emissao",
                {
                    "norma_versao": cert.norma_versao,
                    "fingerprint": cert.chave_publica_fingerprint,
                    "caminho_json": str(destino),
                    "caminho_pdf": str(pdf_dest) if pdf_dest else "",
                },
            ),
        )
        return cert, destino, pdf_dest

    def verificar_certificado(self, json_path: str) -> bool:
        return bool(verificar_certificado_json(json_path).get("ok"))


def _chave_publica_por_fingerprint(fingerprint: str) -> str | None:
    if not fingerprint:
        return None
    pub = armazenamento.chave_publica_padrao()
    if pub.is_file():
        try:
            pem = pub.read_text(encoding="ascii")
            fp = chaves.fingerprint_chave_publica(chaves.chave_publica_de_pem(pem))
            if fp == fingerprint:
                return pem
        except (OSError, ValueError):
            pass
    return None


def verificar_certificado_json(
    caminho_json: str | Path,
    *,
    chave_publica_path: str | None = None,
    run_id_esperado: str | None = None,
) -> dict[str, Any]:
    """Verifica integridade, assinatura Ed25519, norma e gates de um certificado."""
    resultado: dict[str, Any] = {
        "ok": False,
        "status": "erro",
        "motivo": "",
        "caminho": str(caminho_json),
        "certificado": None,
    }
    p = Path(caminho_json).expanduser()
    if not p.is_file():
        resultado["status"] = "arquivo_nao_encontrado"
        resultado["motivo"] = f"Certificado não encontrado em {p}"
        return resultado
    try:
        dados = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        resultado["status"] = "json_invalido"
        resultado["motivo"] = str(exc)
        return resultado
    if not isinstance(dados, dict):
        resultado["status"] = "certificado_invalido"
        resultado["motivo"] = "conteúdo não é um objeto JSON"
        return resultado
    faltando = [c for c in CAMPOS_CERTIFICADO_OBRIGATORIOS if c not in dados]
    if faltando:
        resultado["status"] = "campos_faltando"
        resultado["motivo"] = f"campos obrigatórios faltando: {', '.join(faltando)}"
        return resultado
    try:
        cert = CertificadoMandos.from_dict(dados)
    except (ValueError, TypeError) as exc:
        resultado["status"] = "certificado_invalido"
        resultado["motivo"] = str(exc)
        return resultado
    resultado["certificado"] = cert

    if cert.esquema != ESQUEMA_CERTIFICADO:
        resultado["status"] = "esquema_desconhecido"
        resultado["motivo"] = f"esquema não reconhecido: {cert.esquema}"
        return resultado
    for campo in (
        "emissor",
        "revisor",
        "repo_url",
        "run_id",
        "norma_versao",
        "ferramenta_versao",
        "criado_em",
        "tree_hash",
    ):
        if not str(getattr(cert, campo)).strip():
            resultado["status"] = "campos_obrigatorios_vazios"
            resultado["motivo"] = f"campo obrigatório vazio: {campo}"
            return resultado
    if not re.fullmatch(r"[0-9a-f]{64}", cert.tree_hash):
        resultado["status"] = "tree_hash_invalido"
        resultado["motivo"] = "tree_hash não é SHA-256 hexadecimal (64 caracteres)"
        return resultado
    if run_id_esperado and cert.run_id != run_id_esperado:
        resultado["status"] = "run_divergente"
        resultado["motivo"] = f"certificado pertence à run {cert.run_id}, não a {run_id_esperado}"
        return resultado
    if cert.status != "valido":
        resultado["status"] = f"certificado_{cert.status}"
        resultado["motivo"] = f"status do certificado: {cert.status}"
        return resultado
    if cert.validade == "tempo-limitado":
        if not cert.valido_ate:
            resultado["status"] = "expirado"
            resultado["motivo"] = "certificado de tempo limitado sem valido_ate"
            return resultado
        try:
            limite = datetime.fromisoformat(cert.valido_ate.replace("Z", "+00:00"))
            if limite.tzinfo is None:
                limite = limite.replace(tzinfo=timezone.utc)
        except ValueError:
            resultado["status"] = "expirado"
            resultado["motivo"] = f"valido_ate inválido: {cert.valido_ate}"
            return resultado
        if datetime.now(timezone.utc) > limite:
            resultado["status"] = "expirado"
            resultado["motivo"] = f"certificado expirou em {cert.valido_ate}"
            return resultado
    if cert.norma_versao not in normas.versoes_embarcadas():
        resultado["status"] = "norma_desconhecida"
        resultado["motivo"] = f"norma não embarcada: {cert.norma_versao}"
        return resultado

    regras = normas.carregar_regras(cert.norma_versao)
    gates_esperados = sorted((regras.get("gates") or {}).keys())
    for gid in gates_esperados:
        info = (cert.gates or {}).get(gid) or {}
        if info.get("obrigatorio", True) and not info.get("atendido"):
            resultado["status"] = "gates_pendentes"
            resultado["motivo"] = f"gate {gid} não atendido no certificado"
            return resultado
    if cert.assinatura_tipo != "ed25519-local":
        resultado["status"] = "assinatura_invalida"
        resultado["motivo"] = f"tipo de assinatura não suportado: {cert.assinatura_tipo}"
        return resultado

    publica = None
    if chave_publica_path:
        try:
            publica = chaves.carregar_chave_publica(chave_publica_path)
        except (chaves.ChaveDesconhecidaError, FileNotFoundError, ValueError, OSError) as exc:
            resultado["status"] = "chave_desconhecida"
            resultado["motivo"] = str(exc)
            return resultado
        fp = chaves.fingerprint_chave_publica(publica)
        if fp != cert.chave_publica_fingerprint:
            resultado["status"] = "chave_desconhecida"
            resultado["motivo"] = "fingerprint da chave fornecida não corresponde ao certificado"
            return resultado
    else:
        if cert.chave_publica:
            try:
                publica = chaves.chave_publica_de_pem(cert.chave_publica)
            except ValueError as exc:
                resultado["status"] = "assinatura_invalida"
                resultado["motivo"] = f"chave pública embutida inválida: {exc}"
                return resultado
        else:
            pem = _chave_publica_por_fingerprint(cert.chave_publica_fingerprint)
            if not pem:
                resultado["status"] = "chave_desconhecida"
                resultado["motivo"] = "certificado sem chave pública embutida e chave local não encontrada"
                return resultado
            publica = chaves.chave_publica_de_pem(pem)

    fp_calc = chaves.fingerprint_chave_publica(publica)
    if fp_calc != cert.chave_publica_fingerprint:
        resultado["status"] = "chave_desconhecida"
        resultado["motivo"] = "fingerprint calculado da chave pública difere do certificado"
        return resultado

    import base64

    try:
        assinatura = base64.b64decode(cert.assinatura, validate=True)
    except Exception:
        resultado["status"] = "assinatura_invalida"
        resultado["motivo"] = "assinatura base64 inválida"
        return resultado
    if not chaves.verificar_assinatura(publica, cert.to_json_canonico(), assinatura):
        resultado["status"] = "assinatura_invalida"
        resultado["motivo"] = "assinatura Ed25519 não confere com o conteúdo canônico"
        return resultado

    resultado["ok"] = True
    resultado["status"] = "valido"
    resultado["motivo"] = "certificado íntegro, assinatura Ed25519 válida e gates atendidos"
    return resultado
