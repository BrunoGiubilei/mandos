# SPDX-License-Identifier: MIT
"""Fluxo de revisão humana (interativo e por arquivo) e persistência incremental."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from . import armazenamento, normas
from .modelo import (
    CONFIRMACOES_VALIDAS,
    DECISOES_VALIDAS,
    DecisaoHumana,
    agora_iso,
)
from .utilitarios import ler_json

_LABEL_CONFIRMACAO = {
    "registros": "registros de requisitos/ADRs/prompts (G3)",
    "rastreabilidade": "matriz de rastreabilidade (G4)",
    "achados": "achados, decisões e riscos aceitos (G5)",
}
_SEVERIDADES = ("baixa", "media", "alta")


def _normalizar_decisoes(
    decisoes: list[dict[str, Any]] | None,
    achados: dict[str, dict],
    revisor_padrao: str,
    existentes: list[dict],
) -> list[dict]:
    por_achado = {str(d.get("achado_id", "")): d for d in existentes if isinstance(d, dict)}
    for entrada in decisoes or []:
        if not isinstance(entrada, dict):
            raise ValueError("Cada decisão deve ser um objeto JSON.")
        aid = str(
            entrada.get("achado_id")
            or entrada.get("id_achado")
            or (entrada.get("id") if str(entrada.get("id", "")) in achados else "")
            or ""
        ).strip()
        if not aid:
            raise ValueError("Decisão sem achado_id.")
        if aid not in achados:
            raise ValueError(f"Achado inexistente: {aid}")
        decisao_valor = str(entrada.get("decisao", "")).strip()
        if decisao_valor not in DECISOES_VALIDAS:
            raise ValueError(
                f"Decisão inválida para {aid}: {decisao_valor!r}. Use uma de: {', '.join(DECISOES_VALIDAS)}"
            )
        revisor = str(entrada.get("revisor") or revisor_padrao or "").strip()
        if not revisor:
            raise ValueError(f"Revisor humano obrigatório na decisão de {aid}.")
        justificativa = str(entrada.get("justificativa", "")).strip()
        if not justificativa:
            raise ValueError(f"Justificativa obrigatória na decisão de {aid}.")
        severidade_ajustada = entrada.get("severidade_ajustada")
        if severidade_ajustada is not None:
            severidade_ajustada = str(severidade_ajustada).strip() or None
            if severidade_ajustada and severidade_ajustada not in _SEVERIDADES:
                raise ValueError(f"severidade_ajustada inválida para {aid}: {severidade_ajustada}")
        timestamp = str(entrada.get("timestamp") or agora_iso())
        anterior = por_achado.get(aid)
        dec_id = str(anterior.get("id")) if anterior and anterior.get("id") else f"dec-{len(por_achado) + 1:03d}"
        achado = achados.get(aid, {})
        nova = DecisaoHumana(
            id=dec_id,
            achado_id=aid,
            decisao=decisao_valor,
            titulo=str(achado.get("tipo", "")),
            descricao=str(achado.get("descricao", "")),
            aceito=decisao_valor == "risco_aceito",
            justificativa=justificativa,
            timestamp=timestamp,
            revisor=revisor,
            severidade_ajustada=severidade_ajustada,
        ).to_dict()
        por_achado[aid] = nova
    return list(por_achado.values())


def aplicar_revisao(
    run_id: str,
    *,
    revisor: str | None = None,
    decisoes: list[dict[str, Any]] | None = None,
    confirmacoes: dict[str, Any] | None = None,
    registros: list[dict[str, Any]] | None = None,
    observacoes: str | None = None,
) -> dict:
    """Valida e aplica revisão humana de forma incremental e atômica."""
    run = armazenamento.carregar_run(run_id)
    analise = run.get("analise") or {}
    if not analise.get("executada_em"):
        raise ValueError("Execute 'mandos analisar' antes de revisar a run.")
    achados = {
        str(a.get("id", "")): a
        for a in (analise.get("achados") or [])
        if isinstance(a, dict) and a.get("id")
    }
    rev = dict(run.get("revisao") or {})
    revisor_efetivo = (revisor or rev.get("revisor") or "").strip()
    if not revisor_efetivo:
        raise ValueError("Revisor humano obrigatório (informe --revisor ou campo 'revisor').")

    if decisoes is not None or revisor or confirmacoes is not None or registros is not None or observacoes is not None:
        rev["revisor"] = revisor_efetivo
        rev.setdefault("iniciada_em", agora_iso())

    if decisoes:
        rev["decisoes"] = _normalizar_decisoes(
            decisoes, achados, revisor_efetivo, list(rev.get("decisoes") or [])
        )

    if confirmacoes:
        atuais = dict(rev.get("confirmacoes") or {})
        for tipo, info in confirmacoes.items():
            if tipo not in CONFIRMACOES_VALIDAS:
                raise ValueError(f"Tipo de confirmação inválido: {tipo}")
            if not isinstance(info, dict):
                raise ValueError(f"Confirmação '{tipo}' deve ser um objeto com confirmado/justificativa.")
            confirmado = bool(info.get("confirmado", False))
            revisor_conf = str(info.get("revisor") or revisor_efetivo).strip()
            justificativa = str(info.get("justificativa", "")).strip()
            if not revisor_conf:
                raise ValueError(f"Revisor humano obrigatório na confirmação '{tipo}'.")
            if confirmado and not justificativa:
                raise ValueError(f"Justificativa obrigatória para confirmar '{tipo}'.")
            atuais[tipo] = {
                "confirmado": confirmado,
                "revisor": revisor_conf,
                "justificativa": justificativa,
                "timestamp": str(info.get("timestamp") or agora_iso()),
            }
        rev["confirmacoes"] = atuais

    if registros:
        lista = list(rev.get("registros") or [])
        for reg in registros:
            if not isinstance(reg, dict):
                raise ValueError("Cada registro deve ser um objeto JSON.")
            tipo = str(reg.get("tipo", "")).strip().lower()
            if tipo not in ("requisito", "adr", "prompt"):
                raise ValueError(f"Tipo de registro inválido: {tipo!r}")
            referencia = str(reg.get("referencia") or reg.get("descricao") or "").strip()
            if not referencia:
                raise ValueError("Registro sem referência/descrição.")
            lista.append(
                {
                    "id": f"reg-{len(lista) + 1:03d}",
                    "tipo": tipo,
                    "referencia": referencia,
                    "descricao": str(reg.get("descricao") or "").strip(),
                    "revisor": str(reg.get("revisor") or revisor_efetivo).strip(),
                    "timestamp": str(reg.get("timestamp") or agora_iso()),
                }
            )
        rev["registros"] = lista

    if observacoes is not None:
        rev["observacoes"] = str(observacoes)

    # concluída quando todas as confirmações foram dadas e não há achado pendente
    confs = rev.get("confirmacoes") or {}
    todas_conf = all((confs.get(t) or {}).get("confirmado") for t in CONFIRMACOES_VALIDAS)
    decs = rev.get("decisoes") or []
    por_achado = {str(d.get("achado_id")): d for d in decs if isinstance(d, dict)}
    achados_ok = all((por_achado.get(aid) or {}).get("decisao") not in (None, "pendente") for aid in achados)
    rev["concluida_em"] = agora_iso() if (todas_conf and achados_ok) else ""

    atualizacoes: dict[str, Any] = {"revisao": rev}
    if run.get("emissao"):
        anteriores = list(run.get("emissoes_anteriores") or [])
        anteriores.append(run["emissao"])
        atualizacoes["emissoes_anteriores"] = anteriores
        atualizacoes["emissao"] = {}
    # registra retrato derivado dos gates (G6 volta a pendente se a emissão foi invalidada)
    projetado = {**run, **atualizacoes}
    rev["gates"] = normas.avaliar_gates(projetado)
    atualizacoes["revisao"] = rev

    return armazenamento.atualizar_run(
        run_id,
        atualizacoes,
        evento=armazenamento.novo_evento(
            "revisao",
            {
                "revisor": revisor_efetivo,
                "decisoes": len(rev.get("decisoes") or []),
                "confirmacoes": sorted(k for k, v in confs.items() if (v or {}).get("confirmado")),
            },
        ),
    )


def revisar_por_arquivo(
    run_id: str,
    caminho: str | Path,
    *,
    revisor: str | None = None,
) -> dict:
    """Aplica decisões/confirmações a partir de JSON (modo não interativo)."""
    p = Path(caminho).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"Arquivo de decisões não encontrado: {p}")
    try:
        dados = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido em {p}: {exc}") from exc
    if not isinstance(dados, dict):
        raise ValueError("Arquivo de decisões deve conter um objeto JSON.")

    revisor_arquivo = str(dados.get("revisor") or revisor or "").strip()
    decisoes = dados.get("decisoes")
    if decisoes is not None and not isinstance(decisoes, list):
        raise ValueError("'decisoes' deve ser uma lista.")

    confirmacoes: dict[str, Any] = {}
    if isinstance(dados.get("confirmacoes"), dict):
        for k, v in dados["confirmacoes"].items():
            confirmacoes[k] = v if isinstance(v, dict) else {"confirmado": bool(v), "justificativa": ""}
    for tipo in CONFIRMACOES_VALIDAS:
        chave_bool = f"confirmar_{tipo}"
        if chave_bool in dados:
            confirmacoes.setdefault(
                tipo,
                {
                    "confirmado": bool(dados.get(chave_bool)),
                    "justificativa": str(dados.get(f"justificativa_{tipo}", "") or ""),
                },
            )

    registros = dados.get("registros")
    if registros is not None and not isinstance(registros, list):
        raise ValueError("'registros' deve ser uma lista.")

    return aplicar_revisao(
        run_id,
        revisor=revisor_arquivo or None,
        decisoes=decisoes,
        confirmacoes=confirmacoes or None,
        registros=registros,
        observacoes=dados.get("observacoes") if isinstance(dados.get("observacoes"), str) else None,
    )


def _perguntar(prompt: str, input_func: Callable[[str], str]) -> str | None:
    try:
        return input_func(prompt)
    except EOFError:
        return None


def imprimir_resumo_run(run: dict) -> None:
    snap = run.get("snapshot") or {}
    analise = run.get("analise") or {}
    inv = analise.get("inventario") or {}
    print(f"Run: {run.get('run_id', '?')}")
    print(f"Repositório: {snap.get('repo_url', '')}")
    print(f"Ref: {snap.get('ref', 'HEAD')} | Commit: {snap.get('commit', '') or 'N/A'}")
    print(f"Tree Hash: {snap.get('tree_hash', '')}")
    print(
        f"Inventário: {inv.get('total_arquivos', 0)} arquivos | "
        f"linguagens: {', '.join(sorted((inv.get('linguagens') or {}).keys())) or 'nenhuma'} | "
        f"dependências: {len(inv.get('dependencias') or [])}"
    )
    achados = analise.get("achados") or []
    print(f"Achados: {len(achados)}")
    for a in achados:
        linha = f":{a.get('linha_inicial')}" if a.get("linha_inicial") else ""
        print(
            f"  [{a.get('id')}] ({a.get('severidade')}) {a.get('tipo')} — "
            f"{a.get('arquivo')}{linha} | {a.get('descricao')}"
        )
        if a.get("evidencia_raw"):
            print(f"      evidência: {a.get('evidencia_raw')}")
        if a.get("regra_id"):
            print(f"      regra: {a.get('origem')}")
    lacunas = analise.get("lacunas") or []
    print(f"Lacunas: {len(lacunas)}")
    for lac in lacunas:
        print(f"  [{lac.get('id')}] ({lac.get('severidade')}) {lac.get('descricao')}")
    rastreabilidade = analise.get("rastreabilidade") or []
    print(f"Rastreabilidade: {len(rastreabilidade)} itens")
    artefatos = analise.get("artefatos") or {}
    print(
        "Artefatos: "
        f"requisitos={len(artefatos.get('requisitos') or [])}, "
        f"adrs={len(artefatos.get('adrs') or [])}, "
        f"prompts={len(artefatos.get('prompts') or [])}, "
        f"documentos={len(artefatos.get('documentos') or [])}"
    )


def imprimir_gates(gates: dict[str, dict]) -> None:
    print("\nGates da norma:")
    for gid, info in gates.items():
        status = "ATENDIDO" if info.get("atendido") else "PENDENTE"
        print(f"  {gid} [{status}] {info.get('descricao', '')}")
        if not info.get("atendido") and info.get("pendencia"):
            print(f"      pendência: {info.get('pendencia')}")


def imprimir_status(run_id: str, versao: str | None = None) -> dict:
    run = armazenamento.carregar_run(run_id)
    imprimir_resumo_run(run)
    gates = normas.avaliar_gates(run, versao)
    imprimir_gates(gates)
    return gates


def revisar_interativo(
    run_id: str,
    *,
    revisor: str | None = None,
    input_func: Callable[[str], str] | None = None,
) -> dict:
    """Revisão humana interativa com salvamento incremental (retomável)."""
    if input_func is None:
        input_func = input
    run = armazenamento.carregar_run(run_id)
    analise = run.get("analise") or {}
    if not analise.get("executada_em"):
        raise ValueError("Execute 'mandos analisar' antes de revisar a run.")
    imprimir_resumo_run(run)

    revisor_efetivo = (revisor or "").strip()
    if not revisor_efetivo:
        resposta = _perguntar("\nNome do revisor humano: ", input_func)
        if resposta is None:
            raise ValueError("Revisor humano obrigatório; revisão não alterada.")
        revisor_efetivo = resposta.strip()
    if not revisor_efetivo:
        raise ValueError("Revisor humano obrigatório; revisão não alterada.")

    existentes = {
        str(d.get("achado_id")): d
        for d in ((run.get("revisao") or {}).get("decisoes") or [])
        if isinstance(d, dict)
    }
    achados = analise.get("achados") or []
    if achados:
        print("\nDecisões por achado (revisor: %s)" % revisor_efetivo)
    for achado in achados:
        aid = str(achado.get("id", ""))
        atual = existentes.get(aid)
        if atual and atual.get("decisao") != "pendente":
            print(f"  {aid}: já decidido ({atual.get('decisao')}) — mantendo.")
            continue
        print(
            f"\n  {aid} [{achado.get('severidade')}] {achado.get('arquivo')}:{achado.get('linha_inicial')} — "
            f"{achado.get('descricao')}"
        )
        if achado.get("evidencia_raw"):
            print(f"    evidência: {achado.get('evidencia_raw')}")

        decisao_valor = ""
        while decisao_valor not in DECISOES_VALIDAS:
            resp = _perguntar(
                f"  Decisão para {aid} [confirmado/risco_aceito/falso_positivo/pendente]: ",
                input_func,
            )
            if resp is None:
                print("\nEntrada encerrada; respostas parciais salvas.")
                return armazenamento.carregar_run(run_id)
            decisao_valor = resp.strip().lower()
            if decisao_valor in ("1", "confirmar"):
                decisao_valor = "confirmado"
            elif decisao_valor in ("2", "aceitar"):
                decisao_valor = "risco_aceito"
            elif decisao_valor in ("3", "descartar"):
                decisao_valor = "falso_positivo"
            elif decisao_valor == "4":
                decisao_valor = "pendente"
            if decisao_valor not in DECISOES_VALIDAS:
                print(f"  Valor inválido. Opções: {', '.join(DECISOES_VALIDAS)}")

        justificativa = ""
        while not justificativa:
            resp = _perguntar("  Justificativa (obrigatória): ", input_func)
            if resp is None:
                print("\nEntrada encerrada; respostas parciais salvas.")
                return armazenamento.carregar_run(run_id)
            justificativa = resp.strip()
            if not justificativa:
                print("  Justificativa não pode ser vazia.")

        severidade_ajustada = None
        resp = _perguntar("  Ajustar severidade? [Enter manter / baixa / media / alta]: ", input_func)
        if resp is None:
            aplicar_revisao(
                run_id,
                revisor=revisor_efetivo,
                decisoes=[
                    {
                        "achado_id": aid,
                        "decisao": decisao_valor,
                        "justificativa": justificativa,
                        "severidade_ajustada": None,
                    }
                ],
            )
            print("\nEntrada encerrada; respostas parciais salvas.")
            return armazenamento.carregar_run(run_id)
        resp = resp.strip().lower()
        if resp:
            if resp not in _SEVERIDADES:
                print("  Severidade inválida informada; mantendo severidade original.")
            else:
                severidade_ajustada = resp

        aplicar_revisao(
            run_id,
            revisor=revisor_efetivo,
            decisoes=[
                {
                    "achado_id": aid,
                    "decisao": decisao_valor,
                    "justificativa": justificativa,
                    "severidade_ajustada": severidade_ajustada,
                }
            ],
        )

    run_atual = armazenamento.carregar_run(run_id)
    artefatos = analise.get("artefatos") or {}
    registros_atuais = (run_atual.get("revisao") or {}).get("registros") or []
    tem_artefato = any(bool(artefatos.get(k)) for k in ("requisitos", "adrs", "prompts")) or bool(
        registros_atuais
    )
    if not tem_artefato:
        print(
            "\nNenhum documento de requisitos/ADR/prompt foi detectado no snapshot. "
            "Registros manuais podem ser adicionados para atender ao G3."
        )
        resp = _perguntar("Deseja registrar manualmente requisitos/ADRs/prompts? [s/N]: ", input_func)
        if resp is None:
            print("\nEntrada encerrada; respostas parciais salvas.")
            return armazenamento.carregar_run(run_id)
        if resp.strip().lower() in ("s", "sim", "y", "yes"):
            while True:
                tipo = _perguntar(
                    "  Tipo do registro [requisito/adr/prompt] (Enter para encerrar): ", input_func
                )
                if tipo is None:
                    print("\nEntrada encerrada; respostas parciais salvas.")
                    return armazenamento.carregar_run(run_id)
                tipo = tipo.strip().lower()
                if not tipo:
                    break
                if tipo not in ("requisito", "adr", "prompt"):
                    print("  Tipo inválido. Use requisito, adr ou prompt.")
                    continue
                referencia = _perguntar("  Referência/arquivo: ", input_func)
                if referencia is None:
                    print("\nEntrada encerrada; respostas parciais salvas.")
                    return armazenamento.carregar_run(run_id)
                if not referencia.strip():
                    print("  Referência não pode ser vazia.")
                    continue
                descricao = _perguntar("  Descrição: ", input_func)
                if descricao is None:
                    print("\nEntrada encerrada; respostas parciais salvas.")
                    return armazenamento.carregar_run(run_id)
                aplicar_revisao(
                    run_id,
                    revisor=revisor_efetivo,
                    registros=[
                        {
                            "tipo": tipo,
                            "referencia": referencia.strip(),
                            "descricao": descricao.strip(),
                        }
                    ],
                )
                print("  Registro salvo.")
        run_atual = armazenamento.carregar_run(run_id)

    confirmacoes_existentes = ((run_atual.get("revisao") or {}).get("confirmacoes") or {})
    for tipo in CONFIRMACOES_VALIDAS:
        atual_conf = confirmacoes_existentes.get(tipo) or {}
        if atual_conf.get("confirmado"):
            print(f"\nConfirmação '{tipo}' já registrada — mantendo.")
            continue
        resp_bool = None
        while resp_bool is None:
            resp = _perguntar(
                f"\nConfirma {_LABEL_CONFIRMACAO[tipo]}? [s/N]: ",
                input_func,
            )
            if resp is None:
                print("\nEntrada encerrada; respostas parciais salvas.")
                return armazenamento.carregar_run(run_id)
            valor = resp.strip().lower()
            if valor in ("s", "sim", "y", "yes"):
                resp_bool = True
            elif valor in ("", "n", "nao", "não", "no"):
                resp_bool = False
                print("  Gate correspondente permanecerá pendente.")
        if not resp_bool:
            continue
        justificativa = ""
        while not justificativa:
            resp = _perguntar("  Justificativa (obrigatória): ", input_func)
            if resp is None:
                print("\nEntrada encerrada; respostas parciais salvas.")
                return armazenamento.carregar_run(run_id)
            justificativa = resp.strip()
            if not justificativa:
                print("  Justificativa não pode ser vazia.")
        aplicar_revisao(
            run_id,
            revisor=revisor_efetivo,
            confirmacoes={
                tipo: {
                    "confirmado": True,
                    "revisor": revisor_efetivo,
                    "justificativa": justificativa,
                }
            },
        )

    run_final = armazenamento.carregar_run(run_id)
    imprimir_gates(normas.avaliar_gates(run_final))
    return run_final
