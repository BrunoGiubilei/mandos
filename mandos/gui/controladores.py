# SPDX-License-Identifier: MIT
"""Lógica de apresentação da GUI sem dependência de GTK (testável sem display)."""

from __future__ import annotations

import unicodedata
from datetime import datetime, timezone
from typing import Any

from .. import normas
from ..modelo import CONFIRMACOES_VALIDAS, DECISOES_VALIDAS

ROTULOS_ESTADO = {
    "sem_snapshot": "Snapshot incompleto",
    "sem_analise": "Sem análise",
    "aguardando_revisao": "Aguardando revisão",
    "em_revisao": "Em revisão",
    "emissao_invalidada": "Emissão invalidada",
    "pronta": "Pronta para emitir",
    "emitida": "Emitida",
}

ROTULOS_DECISAO = {
    "pendente": "Pendente",
    "confirmado": "Confirmado",
    "risco_aceito": "Risco aceito",
    "falso_positivo": "Falso positivo",
}

ROTULOS_SEVERIDADE = {
    "baixa": "Baixa",
    "media": "Média",
    "alta": "Alta",
}

INFO_CONFIRMACOES = {
    "registros": {
        "gate": "G3",
        "titulo": "Registros de requisitos, ADRs e prompts",
        "texto": (
            "Confirme que os documentos de requisitos, ADRs e prompts foram registrados ou "
            "revisados. Se o snapshot não tiver esses artefatos, cadastre um registro manual."
        ),
    },
    "rastreabilidade": {
        "gate": "G4",
        "titulo": "Revisão da matriz de rastreabilidade",
        "texto": "Confirme que a matriz requisito ↔ código ↔ teste ↔ documentação foi revisada.",
    },
    "achados": {
        "gate": "G5",
        "titulo": "Achados, decisões e riscos aceitos",
        "texto": "Confirme que todos os achados foram decididos e os riscos aceitos estão justificados.",
    },
}


def normalizar_texto(valor: Any) -> str:
    """Minúsculas e sem acentos, para busca tolerante."""
    texto = unicodedata.normalize("NFKD", str(valor or ""))
    return "".join(c for c in texto if not unicodedata.combining(c)).casefold().strip()


def nome_repositorio(repo_url: str) -> str:
    texto = str(repo_url or "").strip().rstrip("/")
    if not texto:
        return "(repositório sem URL)"
    ultimo = texto.rsplit("/", 1)[-1]
    if ultimo.endswith(".git"):
        ultimo = ultimo[:-4]
    return ultimo or texto


def encurtar(valor: Any, maximo: int = 12) -> str:
    texto = str(valor or "")
    if len(texto) <= maximo:
        return texto
    return texto[:maximo] + "…"


def formatar_data_hora(valor: Any) -> str:
    texto = str(valor or "").strip()
    if not texto:
        return "—"
    try:
        dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return texto
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    try:
        dt = dt.astimezone()
    except (OverflowError, OSError, ValueError):
        pass
    return dt.strftime("%d/%m/%Y %H:%M")


def gates_ordenados(gates: dict[str, dict]) -> list[tuple[str, dict]]:
    def chave(item: tuple[str, dict]) -> tuple[int, str]:
        gid = item[0]
        digitos = "".join(c for c in gid if c.isdigit())
        return (int(digitos) if digitos else 999, gid)

    return sorted(gates.items(), key=chave)


def pendencias_para_emissao(run: dict, gates: dict[str, dict] | None = None) -> list[str]:
    avaliados = gates if gates is not None else normas.avaliar_gates(run)
    return normas.pendencias_gates(avaliados, ignorar=("G6",))


def estado_run(run: dict) -> tuple[str, str]:
    snapshot = run.get("snapshot") or {}
    if not str(snapshot.get("tree_hash") or "").strip():
        return ("sem_snapshot", ROTULOS_ESTADO["sem_snapshot"])
    analise = run.get("analise") or {}
    if not analise.get("executada_em"):
        return ("sem_analise", ROTULOS_ESTADO["sem_analise"])
    gates = normas.avaliar_gates(run)
    if (gates.get("G6") or {}).get("atendido"):
        return ("emitida", ROTULOS_ESTADO["emitida"])
    obrigatorios = ("G1", "G2", "G3", "G4", "G5")
    if all((gates.get(gid) or {}).get("atendido") for gid in obrigatorios):
        return ("pronta", ROTULOS_ESTADO["pronta"])
    if run.get("emissoes_anteriores"):
        return ("emissao_invalidada", ROTULOS_ESTADO["emissao_invalidada"])
    revisao = run.get("revisao") or {}
    tem_atividade = bool(
        str(revisao.get("revisor") or "").strip()
        or revisao.get("decisoes")
        or revisao.get("confirmacoes")
        or revisao.get("registros")
    )
    if tem_atividade:
        return ("em_revisao", ROTULOS_ESTADO["em_revisao"])
    return ("aguardando_revisao", ROTULOS_ESTADO["aguardando_revisao"])


def resumo_run(run: dict, gates: dict[str, dict] | None = None) -> dict[str, Any]:
    snapshot = run.get("snapshot") or {}
    analise = run.get("analise") or {}
    inventario = analise.get("inventario") or {}
    artefatos = analise.get("artefatos") or {}
    revisao = run.get("revisao") or {}
    gates_avaliados = gates if gates is not None else normas.avaliar_gates(run)
    return {
        "run_id": str(run.get("run_id") or ""),
        "repo_url": str(snapshot.get("repo_url") or ""),
        "repo_nome": nome_repositorio(str(snapshot.get("repo_url") or "")),
        "ref": str(snapshot.get("ref") or "HEAD"),
        "commit": str(snapshot.get("commit") or ""),
        "tree_hash": str(snapshot.get("tree_hash") or ""),
        "snapshot_dir": str(snapshot.get("snapshot_dir") or ""),
        "criado_em": str(run.get("criado_em") or ""),
        "analisada_em": str(analise.get("executada_em") or ""),
        "norma_versao": str(run.get("norma_versao") or analise.get("norma_versao") or ""),
        "total_arquivos": int(inventario.get("total_arquivos") or 0),
        "linguagens": sorted((inventario.get("linguagens") or {}).keys()),
        "total_dependencias": len(inventario.get("dependencias") or []),
        "total_achados": len(analise.get("achados") or []),
        "total_lacunas": len(analise.get("lacunas") or []),
        "total_rastreabilidade": len(analise.get("rastreabilidade") or []),
        "artefatos": {k: len(artefatos.get(k) or []) for k in ("requisitos", "adrs", "prompts", "documentos")},
        "total_decisoes": len(revisao.get("decisoes") or []),
        "total_registros": len(revisao.get("registros") or []),
        "revisor": str(revisao.get("revisor") or ""),
        "gates": gates_avaliados,
    }


def mapa_decisoes(run: dict) -> dict[str, dict]:
    resultado: dict[str, dict] = {}
    for decisao in (run.get("revisao") or {}).get("decisoes") or []:
        if isinstance(decisao, dict) and decisao.get("achado_id"):
            resultado[str(decisao["achado_id"])] = decisao
    return resultado


def decisao_do_achado(run: dict, achado_id: str) -> dict | None:
    return mapa_decisoes(run).get(str(achado_id))


def estado_decisao(run: dict, achado_id: str) -> str:
    decisao = decisao_do_achado(run, achado_id)
    if not decisao or decisao.get("decisao") in (None, "", "pendente"):
        return "pendente"
    return str(decisao.get("decisao"))


def rotulo_decisao_achado(run: dict, achado_id: str) -> str:
    decisao = decisao_do_achado(run, achado_id)
    if not decisao:
        return "Sem decisão"
    return ROTULOS_DECISAO.get(str(decisao.get("decisao") or "pendente"), str(decisao.get("decisao")))


def filtrar_achados(
    run: dict,
    *,
    severidade: str = "",
    tipo: str = "",
    estado: str = "",
    busca: str = "",
) -> list[dict]:
    achados = (run.get("analise") or {}).get("achados") or []
    termo = normalizar_texto(busca)
    resultado: list[dict] = []
    for achado in achados:
        if not isinstance(achado, dict):
            continue
        if severidade and str(achado.get("severidade") or "") != severidade:
            continue
        if tipo and str(achado.get("tipo") or "") != tipo:
            continue
        if estado and estado_decisao(run, str(achado.get("id") or "")) != estado:
            continue
        if termo:
            campos = " ".join(
                str(achado.get(k) or "")
                for k in ("id", "tipo", "descricao", "arquivo", "regra_id", "evidencia_raw", "origem")
            )
            if termo not in normalizar_texto(campos):
                continue
        resultado.append(achado)
    return resultado


def tipos_de_achado(run: dict) -> list[str]:
    tipos = {
        str(a.get("tipo") or "")
        for a in ((run.get("analise") or {}).get("achados") or [])
        if isinstance(a, dict) and str(a.get("tipo") or "")
    }
    return sorted(tipos)


def contagens_achados(run: dict) -> dict[str, int]:
    achados = (run.get("analise") or {}).get("achados") or []
    contagem = {chave: 0 for chave in ROTULOS_DECISAO}
    for achado in achados:
        if isinstance(achado, dict):
            estado = estado_decisao(run, str(achado.get("id") or ""))
            contagem[estado] = contagem.get(estado, 0) + 1
    return contagem


def exigir_revisor(valor: Any) -> str:
    texto = str(valor or "").strip()
    if not texto:
        raise ValueError("Informe o nome da pessoa revisora antes de salvar.")
    return texto


def validar_decisao(revisor: Any, decisao: Any, justificativa: Any, severidade_ajustada: Any = None) -> dict:
    revisor_limpo = exigir_revisor(revisor)
    valor = str(decisao or "").strip()
    if valor not in DECISOES_VALIDAS:
        raise ValueError("Selecione explicitamente uma decisão para o achado.")
    justificativa_limpa = str(justificativa or "").strip()
    if not justificativa_limpa:
        raise ValueError("A justificativa é obrigatória para registrar a decisão.")
    severidade = str(severidade_ajustada).strip() if severidade_ajustada not in (None, "") else None
    if severidade and severidade not in ROTULOS_SEVERIDADE:
        raise ValueError(f"Severidade ajustada inválida: {severidade}")
    return {
        "revisor": revisor_limpo,
        "decisao": valor,
        "justificativa": justificativa_limpa,
        "severidade_ajustada": severidade,
    }


def validar_confirmacao(revisor: Any, confirmado: bool, justificativa: Any) -> dict:
    revisor_limpo = exigir_revisor(revisor)
    justificativa_limpa = str(justificativa or "").strip()
    if confirmado and not justificativa_limpa:
        raise ValueError("A justificativa é obrigatória para confirmar o gate.")
    return {
        "revisor": revisor_limpo,
        "confirmado": bool(confirmado),
        "justificativa": justificativa_limpa,
    }


def validar_registro(revisor: Any, tipo: Any, referencia: Any, descricao: Any = "") -> dict:
    revisor_limpo = exigir_revisor(revisor)
    tipo_limpo = str(tipo or "").strip().lower()
    if tipo_limpo not in ("requisito", "adr", "prompt"):
        raise ValueError("Tipo de registro inválido. Use requisito, adr ou prompt.")
    ref_limpa = str(referencia or "").strip()
    if not ref_limpa:
        raise ValueError("Informe a referência ou descrição do registro.")
    return {
        "revisor": revisor_limpo,
        "tipo": tipo_limpo,
        "referencia": ref_limpa,
        "descricao": str(descricao or "").strip(),
    }


def validar_emissao(emissor: Any) -> str:
    texto = str(emissor or "").strip()
    if not texto:
        raise ValueError("Informe quem está emitindo o certificado (pessoa ou equipe).")
    return texto


def confirmacoes_do_run(run: dict) -> dict[str, dict]:
    confirmacoes = ((run.get("revisao") or {}).get("confirmacoes") or {}) if isinstance(run.get("revisao"), dict) else {}
    resultado: dict[str, dict] = {}
    for tipo in CONFIRMACOES_VALIDAS:
        info = confirmacoes.get(tipo)
        resultado[tipo] = dict(info) if isinstance(info, dict) else {}
    return resultado


def descricao_confirmacao(info: dict | None) -> str:
    if not info or not info.get("confirmado"):
        return "Não confirmado"
    revisor = str(info.get("revisor") or "—")
    quando = formatar_data_hora(info.get("timestamp"))
    return f"Confirmado por {revisor} em {quando}"


def registros_do_run(run: dict) -> list[dict]:
    return [r for r in ((run.get("revisao") or {}).get("registros") or []) if isinstance(r, dict)]


def texto_gate(gate_id: str, info: dict) -> str:
    estado = "Atendido" if info.get("atendido") else "Pendente"
    linhas = [f"{gate_id} — {estado}", "", str(info.get("descricao") or "")]
    evidencias = info.get("evidencias") or []
    if evidencias:
        linhas.extend(["", "Evidências:", *[f"• {e}" for e in evidencias]])
    if not info.get("atendido") and info.get("pendencia"):
        linhas.extend(["", f"Pendência: {info.get('pendencia')}"])
    return "\n".join(linhas).strip()


def texto_verificacao(resultado: dict) -> str:
    if not resultado.get("ok"):
        status = resultado.get("status") or "erro"
        return f"Motivo: {resultado.get('motivo') or 'erro desconhecido'}\n\nStatus: {status}"
    cert = resultado.get("certificado")
    if cert is None:
        return "Certificado válido."
    linhas = [
        f"Esquema: {cert.esquema}",
        f"Emissor: {cert.emissor}",
        f"Revisor: {cert.revisor}",
        f"Repositório: {cert.repo_url}",
        f"Ref: {cert.repo_ref} | Commit: {cert.commit or 'N/A'}",
        f"Tree Hash: {cert.tree_hash}",
        f"Run ID: {cert.run_id}",
        f"Norma: {cert.norma_versao} | Ferramenta: {cert.ferramenta_versao}",
        f"Criado em: {cert.criado_em}",
        f"Status: {cert.status} | Validade: {cert.validade}",
        f"Assinatura: {cert.assinatura_tipo}",
        f"Fingerprint: {cert.chave_publica_fingerprint}",
    ]
    return "\n".join(linhas)


def texto_atualizacao_norma(info: dict) -> str:
    if info.get("offline"):
        linhas = [
            f"Modo offline: não foi possível consultar {info.get('url') or 'a norma remota'}.",
            f"Erro: {info.get('erro') or 'falha de rede'}",
            f"Norma local: {info.get('local') or '?'}",
        ]
        cache = info.get("cache") or {}
        if cache.get("remota"):
            linhas.append(f"Última versão remota em cache: {cache.get('remota')}")
        return "\n".join(linhas)
    linhas = [
        f"Norma local: {info.get('local') or '?'}",
        f"Norma remota: {info.get('remota') or '?'}",
        f"URL: {info.get('url') or '?'}",
    ]
    if info.get("disponivel"):
        linhas.append(
            f"Nova versão disponível ({info.get('remota')}). "
            "Use a reemissão para certificar uma run sob essa versão quando ela estiver embarcada."
        )
    else:
        linhas.append("A norma local está atualizada em relação à remota.")
    if info.get("consultado_em"):
        linhas.append(f"Consultado em: {formatar_data_hora(info.get('consultado_em'))}")
    return "\n".join(linhas)
