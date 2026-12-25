# SPDX-License-Identifier: MIT
"""CLI principal do Mandos.

Comandos disponíveis:
  mandos snapshot --repo <url|caminho>     # Snapshot reproduzível
  mandos analisar --repo <run-id>          # Análise estática (Aulë, Vairë, Oromë)
  mandos revisar [run-id]                  # Revisão humana e gates G1–G6
  mandos emitir [--run-id <id>]            # Certificado JSON assinado (+ PDF opcional)
  mandos verificar [run-id] --caminho <f>  # Verificação criptográfica do certificado
  mandos chave gerar|listar                # Chaves Ed25519 locais
  mandos norma --ver|--listar|--atualizar  # Norma versionada e reemissão
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import armazenamento, chaves, core, normas, revisao, snapshot as snapshot_mod
from .analise import analisar_run
from .core import Mandos
from .modelo import CertificadoMandos
from .versao import NOME, VERSAO


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mandos",
        description="Mandos: snapshot, análise estática, revisão humana e certificação de processo.",
    )
    parser.add_argument("--version", action="version", version=f"{NOME} {VERSAO}")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_snapshot = sub.add_parser("snapshot", help="Criar snapshot de um repositório")
    p_snapshot.add_argument("--repo", required=True, help="URL do repositório ou caminho local absoluto")
    p_snapshot.add_argument("--ref", help="Ref específica (tag, branch ou hash)")
    p_snapshot.add_argument("--output", "-o", help="Diretório da run (padrão: XDG_DATA_HOME/mandos/runs/<id>)")
    p_snapshot.add_argument("--run-id", help="ID de execução explícito")
    p_snapshot.add_argument(
        "--inventario-only",
        action="store_true",
        help="Apenas inventário (para caminho local não copia o repositório para a run)",
    )

    p_analisar = sub.add_parser("analisar", help="Análise estática completa de um snapshot")
    p_analisar.add_argument("--repo", required=True, help="ID da run (ou caminho para a run)")
    p_analisar.add_argument(
        "--interativo", "-i", action="store_true", help="Iniciar revisão interativa após a análise"
    )

    p_revisar = sub.add_parser("revisar", help="Revisão humana interativa / status dos gates")
    p_revisar.add_argument("run_id", nargs="?", help="ID da run (padrão: mais recente)")
    p_revisar.add_argument("--revisor", help="Nome do revisor humano")
    p_revisar.add_argument("--decisoes", metavar="ARQUIVO", help="Aplicar decisões/confirmações de JSON")
    p_revisar.add_argument("--status", action="store_true", help="Mostrar gates e pendências")

    p_emitir = sub.add_parser("emitir", help="Emitir certificado Mandos assinado (Ed25519)")
    p_emitir.add_argument("--run-id", help="ID da run (padrão: mais recente)")
    p_emitir.add_argument("--emissor", default="equipe", help="Quem emite (pessoa ou 'equipe')")
    p_emitir.add_argument("--output", "-o", help="Arquivo JSON de saída")
    p_emitir.add_argument(
        "--pdf",
        nargs="?",
        const="",
        default=None,
        metavar="CAMINHO",
        help="Gerar PDF legível (sem caminho: ao lado do JSON)",
    )
    p_emitir.add_argument("--chave", help="Caminho da chave privada Ed25519")
    p_emitir.add_argument("--norma", help="Versão da norma (padrão: a da run/atual)")

    p_verificar = sub.add_parser("verificar", help="Verificar certificado emitido")
    p_verificar.add_argument("run_id", nargs="?", help="ID da run (opcional se --caminho informado)")
    p_verificar.add_argument("--caminho", help="Caminho do certificado JSON")
    p_verificar.add_argument("--chave", help="Caminho da chave pública PEM (opcional)")

    p_chave = sub.add_parser("chave", help="Gerenciar chaves Ed25519 locais")
    sub_chave = p_chave.add_subparsers(dest="acao", required=True)
    p_chave_gen = sub_chave.add_parser("gerar", help="Gerar par de chaves Ed25519")
    p_chave_gen.add_argument("--output", "-o", help="Diretório para salvar chaves")
    p_chave_gen.add_argument("--forcar", action="store_true", help="Sobrescrever chaves existentes")
    p_chave_list = sub_chave.add_parser("listar", help="Listar chaves salvas")
    p_chave_list.add_argument("--output", "-o", help="Diretório de chaves")

    p_norma = sub.add_parser("norma", help="Ver/atualizar norma Mandos")
    p_norma.add_argument(
        "--ver", nargs="?", const="", metavar="VERSAO", help="Mostrar norma atual (ou versão específica)"
    )
    p_norma.add_argument("--listar", action="store_true", help="Listar versões embarcadas")
    p_norma.add_argument("--atualizar", action="store_true", help="Consultar norma remota (modo offline seguro)")
    p_norma.add_argument("--verificar", action="store_true", help="Alias de --atualizar")
    p_norma.add_argument("--reemitir", metavar="RUN_ID", help="Reemitir certificado de uma run")
    p_norma.add_argument("--norma", dest="norma_reemissao", metavar="VERSAO", help="Versão alvo da reemissão")

    return parser


def cmd_snapshot(parsed: argparse.Namespace) -> int:
    resultado = snapshot_mod.snapshot(
        repo=parsed.repo,
        ref=parsed.ref,
        output_dir=Path(parsed.output) if parsed.output else None,
        inventario_only=parsed.inventario_only,
        run_id=parsed.run_id,
    )
    snap = resultado["snapshot"]
    print("Snapshot criado com sucesso!")
    print(f"Run ID: {resultado['run_id']}")
    print(f"Repositório: {snap['repo_url']}")
    print(f"Ref: {snap['ref']}")
    print(f"Commit: {snap['commit'] or 'N/A'}")
    print(f"Tree Hash (SHA-256): {snap['tree_hash']}")
    inv = (resultado.get("analise") or {}).get("inventario") or {}
    print(f"Arquivos: {inv.get('total_arquivos', 0)}")
    print(f"Linguagens: {', '.join(sorted((inv.get('linguagens') or {}).keys())) or 'nenhuma'}")
    print(f"Diretório do snapshot: {snap['snapshot_dir']}")
    return 0


def cmd_analisar(parsed: argparse.Namespace) -> int:
    run = analisar_run(parsed.repo)
    analise = run["analise"]
    print(f"=== Análise concluída para run {run.get('run_id')} ===")
    print(f"Achados: {len(analise.get('achados') or [])}")
    for a in analise.get("achados") or []:
        print(
            f"  [{a.get('id')}] ({a.get('severidade')}) {a.get('tipo')} — "
            f"{a.get('arquivo')}:{a.get('linha_inicial') or '?'} | {a.get('descricao')}"
        )
    print(f"Lacunas: {len(analise.get('lacunas') or [])}")
    print(f"Rastreabilidade: {len(analise.get('rastreabilidade') or [])} itens")
    inv = analise.get("inventario") or {}
    print(
        f"Inventário: {inv.get('total_arquivos', 0)} arquivos; "
        f"linguagens={', '.join(sorted((inv.get('linguagens') or {}).keys())) or 'nenhuma'}; "
        f"dependências={len(inv.get('dependencias') or [])}"
    )
    print(f"Estado salvo em: {armazenamento.caminho_run(parsed.repo)}")
    if parsed.interativo:
        return _revisar_interativo_wrapper(parsed.repo, None)
    return 0


def cmd_revisar(parsed: argparse.Namespace) -> int:
    if parsed.status:
        identificador = parsed.run_id
        if not identificador:
            run = armazenamento.selecionar_run()
            identificador = run["run_id"]
        revisao.imprimir_status(identificador)
        return 0
    identificador = parsed.run_id
    if not identificador:
        run = armazenamento.selecionar_run()
        identificador = run["run_id"]
    if parsed.decisoes:
        revisao.revisar_por_arquivo(identificador, parsed.decisoes, revisor=parsed.revisor)
        revisao.imprimir_status(identificador)
        return 0
    revisao.revisar_interativo(
        identificador,
        revisor=parsed.revisor,
    )
    return 0


def _revisar_interativo_wrapper(identificador: str, revisor: str | None) -> int:
    revisao.revisar_interativo(identificador, revisor=revisor)
    return 0


def _emitir_run(
    identificador: str | None,
    *,
    emissor: str = "equipe",
    output: str | None = None,
    pdf: str | None = None,
    chave: str | None = None,
    norma: str | None = None,
) -> int:
    run = armazenamento.selecionar_run(identificador)
    run_ident = identificador or str(run.get("run_id") or "")
    if not run_ident:
        raise ValueError("run_id não determinado.")
    versao = norma or str(run.get("norma_versao") or normas.versao_atual())
    mandos = Mandos(norma_versao=versao, run_id=run_ident)
    pdf_path: str | None = None
    if pdf is not None:
        if pdf == "":
            if output:
                pdf_path = str(Path(output).with_suffix(".pdf"))
            else:
                pdf_path = str(armazenamento.caminho_run(run_ident).parent / "certificado-mandos.pdf")
        else:
            pdf_path = pdf
    cert, destino, pdf_final = mandos.emitir(
        emissor=emissor,
        caminho_saida=output,
        chave_privada=chave,
        pdf_path=pdf_path,
    )
    print("=== Certificado emitido ===")
    print(f"Run ID: {cert.run_id}")
    print(f"Emissor: {cert.emissor}")
    print(f"Revisor: {cert.revisor}")
    print(f"Repositório: {cert.repo_url}")
    print(f"Ref: {cert.repo_ref} | Commit: {cert.commit or 'N/A'}")
    print(f"Tree Hash: {cert.tree_hash}")
    print(f"Norma: {cert.norma_versao} | Ferramenta: {cert.ferramenta_versao}")
    print(f"Assinatura: {cert.assinatura_tipo}")
    print(f"Fingerprint: {cert.chave_publica_fingerprint}")
    print(f"Certificado JSON salvo em: {destino}")
    if pdf_final:
        print(f"Certificado PDF salvo em: {pdf_final}")
    print("Este certificado atesta a realização do processo de revisão descrito (autodeclaração verificável).")
    print("Não garante ausência de defeitos; a análise é estática e não executa o código analisado.")
    return 0


def cmd_emitir(parsed: argparse.Namespace) -> int:
    return _emitir_run(
        parsed.run_id,
        emissor=parsed.emissor,
        output=parsed.output,
        pdf=parsed.pdf,
        chave=parsed.chave,
        norma=parsed.norma,
    )


def cmd_verificar(parsed: argparse.Namespace) -> int:
    if not parsed.run_id and not parsed.caminho:
        print("Erro: informe <run_id> e/ou --caminho <certificado.json>.")
        return 1
    caminho = parsed.caminho
    esperado: str | None = None
    if parsed.run_id:
        try:
            run = armazenamento.carregar_run(parsed.run_id)
            esperado = str(run.get("run_id") or parsed.run_id)
            if not caminho:
                emissao = run.get("emissao") or {}
                registrado = str(emissao.get("caminho_json") or "")
                if registrado and Path(registrado).expanduser().is_file():
                    caminho = registrado
                else:
                    base = armazenamento.caminho_run(parsed.run_id).parent / "certificado-mandos.json"
                    if not base.is_file():
                        snap_dir = (run.get("snapshot") or {}).get("snapshot_dir", "")
                        alternativo = Path(snap_dir) / "certificado-mandos.json" if snap_dir else None
                        if alternativo and alternativo.is_file():
                            base = alternativo
                    caminho = str(base)
        except FileNotFoundError:
            if not caminho:
                print(f"Erro: Execução '{parsed.run_id}' não encontrada.")
                return 1
            esperado = parsed.run_id
    resultado = core.verificar_certificado_json(
        caminho or "",
        chave_publica_path=parsed.chave,
        run_id_esperado=esperado,
    )
    if not resultado["ok"]:
        print(f"✗ Certificado inválido ({resultado['status']}): {resultado['motivo']}")
        return 1
    cert: CertificadoMandos = resultado["certificado"]
    print("✓ Certificado válido")
    print(f"  Esquema: {cert.esquema}")
    print(f"  Emissor: {cert.emissor}")
    print(f"  Revisor: {cert.revisor}")
    print(f"  Repositório: {cert.repo_url}")
    print(f"  Ref: {cert.repo_ref} | Commit: {cert.commit or 'N/A'}")
    print(f"  Tree Hash: {cert.tree_hash}")
    print(f"  Run ID: {cert.run_id}")
    print(f"  Norma: {cert.norma_versao} | Ferramenta: {cert.ferramenta_versao}")
    print(f"  Criado em: {cert.criado_em}")
    print(f"  Status: {cert.status} | Validade: {cert.validade}")
    print(f"  Assinatura: {cert.assinatura_tipo}")
    print(f"  Fingerprint: {cert.chave_publica_fingerprint}")
    return 0


def cmd_chave(parsed: argparse.Namespace) -> int:
    if parsed.acao == "gerar":
        info = chaves.gerar_par(output_dir=parsed.output, forcar=parsed.forcar)
        print(f"Par de chaves Ed25519 gerado em: {info['diretorio']}")
        print(f"Fingerprint: {info['fingerprint']}")
        print(f"Chave privada: {info['caminho_privada']} (modo 0600)")
        print(f"Chave pública: {info['caminho_publica']}")
        return 0
    if parsed.acao == "listar":
        lista = chaves.listar_chaves(output_dir=parsed.output)
        if not lista:
            diretorio = parsed.output or armazenamento.chaves_dir()
            print(f"Nenhuma chave encontrada em {diretorio}. Execute 'mandos chave gerar' primeiro.")
            return 0
        for info in lista:
            print(f"Chave privada: {info['caminho_privada']}")
            print(f"  pública: {info['caminho_publica'] or 'ausente'}")
            print(f"  fingerprint: {info['fingerprint'] or 'indeterminado'}")
        return 0
    return 1


def _imprimir_norma(versao: str | None) -> int:
    versao_resolvida = normas.resolver_versao(versao)
    regras = normas.carregar_regras(versao_resolvida)
    print(f"Norma Mandos {regras.get('versao', versao_resolvida)}")
    print(f"Data de publicação: {regras.get('data_publicacao', '?')}")
    print(f"Ferramenta Mandos: {VERSAO}")
    print(f"Gates definidos: {len(regras.get('gates', {}))}")
    print()
    for gate, info in regras.get("gates", {}).items():
        tipo = "Obrigatório" if info.get("obrigatorio") else "Opcional"
        print(f"  {gate}: {tipo} - {info.get('descricao', '—')}")
    return 0


def cmd_norma(parsed: argparse.Namespace) -> int:
    if parsed.listar:
        versoes = normas.versoes_embarcadas()
        atual = normas.versao_atual()
        print(f"Versão atual: {atual}")
        for v in versoes:
            marca = " (atual)" if v == atual else ""
            print(f"  - {v}{marca}")
        return 0
    if parsed.atualizar or parsed.verificar:
        info = normas.verificar_atualizacao()
        if info.get("offline"):
            print(f"Modo offline: não foi possível consultar {info.get('url')} ({info.get('erro', 'erro')}).")
            if info.get("cache"):
                print(f"Última versão remota em cache: {info['cache'].get('remota', '?')}")
            print(f"Norma local: {info.get('local')}")
            return 0
        print(f"Norma local: {info['local']}")
        print(f"Norma remota: {info['remota']} ({info['url']})")
        if info.get("disponivel"):
            print(
                f"Aviso: nova versão da norma disponível ({info['remota']}). "
                "Use 'mandos norma --reemitir <run_id> --norma <versao>' quando aplicável."
            )
        else:
            print("Norma local está atualizada em relação à remota.")
        return 0
    if parsed.reemitir:
        run = armazenamento.selecionar_run(parsed.reemitir)
        versao = normas.resolver_versao(parsed.norma_reemissao)
        emissor = str((run.get("emissao") or {}).get("emissor") or "equipe")
        saida = str(
            armazenamento.caminho_run(parsed.reemitir).parent / f"certificado-mandos-{versao}.json"
        )
        return _emitir_run(
            parsed.reemitir,
            emissor=emissor,
            output=saida,
            norma=versao,
        )
    if parsed.ver is not None:
        return _imprimir_norma(parsed.ver or None)
    print("Uso: mandos norma [--ver [VERSAO]] [--listar] [--atualizar] [--reemitir RUN_ID [--norma VERSAO]]")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = criar_parser()
    args = sys.argv[1:] if argv is None else argv
    try:
        parsed = parser.parse_args(args)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    try:
        if parsed.comando == "snapshot":
            return cmd_snapshot(parsed)
        if parsed.comando == "analisar":
            return cmd_analisar(parsed)
        if parsed.comando == "revisar":
            return cmd_revisar(parsed)
        if parsed.comando == "emitir":
            return cmd_emitir(parsed)
        if parsed.comando == "verificar":
            return cmd_verificar(parsed)
        if parsed.comando == "chave":
            return cmd_chave(parsed)
        if parsed.comando == "norma":
            return cmd_norma(parsed)
        parser.print_help()
        return 1
    except (ValueError, FileNotFoundError, FileExistsError, RuntimeError, PermissionError, json.JSONDecodeError) as exc:
        print(f"Erro: {exc}")
        return 1
    except KeyboardInterrupt:
        print("\nInterrompido pelo usuário.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
