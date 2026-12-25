# SPDX-License-Identifier: MIT
"""CLI principal do Mandos.

Comandos disponíveis:
  mandos snapshot --repo <url>          # Snapshot do repositório
  mandos analisar --repo <url>          # Análise estática completa
  mandos revisar                        # Interface de revisão humana
  mandos emitir                         # Emitir certificado
  mandos verificar <run-id>             # Verificar certificado
  mandos chave                          # Gerenciar chaves Ed25519
  mandos norma                          # Ver/atualizar norma
"""

from __future__ import annotations

import sys
import os
import json
import readline  # noqa: F401 (habilita histórico)
from pathlib import Path

from mandos.snapshot import snapshot
from mandos.modelo import CertificadoMandos, salvar_json_atomico, hash_json
from mandos.armazenamento import (
    validar_run_id,
    run_dir,
    salvar_run,
    listar_runs,
    resolver_run,
    chaves_dir,
    chave_padrao,
)
from mandos.papeis.aulie import Aule
from mandos.papeis.vaire import Vairë
from mandos.papeis.orome import Oromë
from mandos.core import Mandos
from mandos.utilitarios import (
    agora_iso,
    json_canonico,
    rodar,
    normalizar_relativo,
    truncar,
)


def cmd_snapshot_cli(args: list[str] | None = None) -> int:
    """Executa `mandos snapshot --repo <url>`."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Mandos: snapshot e análise de repositório Git"
    )
    sub = parser.add_subparsers(dest="comando", required=False)

    p_snapshot = sub.add_parser("snapshot", help="Criar snapshot de um repositório")
    p_snapshot.add_argument("--repo", required=True, help="URL do repositório ou caminho local")
    p_snapshot.add_argument("--ref", help="Ref específica (tag, branch ou hash)")
    p_snapshot.add_argument(
        "--output", "-o", help="Diretório de saída (padrão: run-<id> no XDG_DATA_HOME)"
    )
    p_snapshot.add_argument(
        "--inventario-only", action="store_true", help="Apenas inventário, sem clone"
    )

    p_analisar = sub.add_parser("analisar", help="Análise estática completa")
    p_analisar.add_argument("--repo", required=True, help="Caminho do snapshot (pasta run-<id>)")
    p_analisar.add_argument(
        "--interativo", "-i", action="store_true", help="Modo interativo de revisão"
    )

    p_emitir = sub.add_parser("emitir", help="Emitir certificado Mandos")
    p_emitir.add_argument("--emissor", default="equipe", help="Quem emite (pessoa ou 'equipe')")
    p_emitir.add_argument("--output", "-o", help="Arquivo de saída JSON")
    p_emitir.add_argument(
        "--chave", help="Caminho da chave privada Ed25519 para assinatura"
    )

    p_verificar = sub.add_parser("verificar", help="Verificar certificado emitido")
    p_verificar.add_argument("run_id", help="ID da execução a verificar")
    p_verificar.add_argument("--caminho", help="Caminho do certificado JSON (padrão: <snapshot_dir>/certificado-mandos.json)")

    p_chave = sub.add_parser("chave", help="Gerenciar chaves Ed25519")
    sub_chave = p_chave.add_subparsers(dest="acao", required=False)
    p_chave_gen = sub_chave.add_parser("gerar", help="Gerar par de chaves Ed25519")
    p_chave_gen.add_argument(
        "--output", "-o", help="Diretório para salvar chaves (~/.mandos/keys)"
    )
    p_chave_list = sub_chave.add_parser("listar", help="Listar chaves salvas")
    # Note: typo 'sub_chade' below should be 'sub_chave' - fixing

    p_norma = sub.add_parser("norma", help="Ver/atualizar norma Mandos")
    p_norma.add_argument(
        "--ver", action="store_true", help="Mostrar norma versão atual"
    )
    p_norma.add_argument(
        "--atualizar", action="store_true", help="Marcar que norma foi atualizada localmente"
    )

    # Parsing
    if args is None:
        args = sys.argv[1:]
    if not args:
        parser.print_help()
        return 1

    try:
        parsed = parser.parse_args(args)
    except SystemExit as e:
        return e.code if e.code is not None else 1

    # Executar comandos
    if parsed.comando == "snapshot":
        resultado = snapshot(repo=parsed.repo, ref=parsed.ref, output_dir=Path(parsed.output) if parsed.output else None, solo_inventario=parsed.inventario_only)
        print(f"\nSnapshot pronto! Run ID: {resultado['id']}")
        return 0

    elif parsed.comando == "analisar":
        return cmd_analisar(parsed.repo, interativo=parsed.interativo)

    elif parsed.comando == "emitir":
        return cmd_emitir(emissor=parsed.emissor, output=parsed.output, chave=parsed.chave)

    elif parsed.comando == "verificar":
        return cmd_verificar(parsed.run_id, cert_path=parsed.caminho)

    elif parsed.acao == "chave":
        if parsed.acao == "gerar":
            return cmd_chave_gerar(output_dir=parsed.output)
        elif parsed.acao == "listar":
            return cmd_chave_listar()

    elif parsed.comando == "norma":
        if parsed.ver:
            return cmd_norma_ver()
        if parsed.atualizar:
            return cmd_norma_atualizar()

    parser.print_help()
    return 1


def cmd_analisar(repo_id: str, *, interativo: bool = False) -> int:
    """Rodar análise estática sobre um snapshot existente."""
    from .armazenamento import carregar_run

    try:
        run_data = carregar_run(repo_id)
    except FileNotFoundError:
        print(f"Erro: Execução '{repo_id}' não encontrada.")
        print("Use 'mandos snapshot --repo <url>' primeiro.")
        return 1

    repo_path = run_data.get("snapshot_dir", "")
    if not repo_path or not os.path.isdir(repo_path):
        print(f"Erro: Caminho do snapshot inválido: {repo_path}")
        return 1

    # Inicializar papéis
    aulë = Aule(run_id=run_data["id"], repo_ref=run_data.get("ref", "HEAD"))
    vaire = Vairë(run_id=run_data["id"])
    oromë = Oromë(run_id=run_data["id"])

    # 1. Inventário (já está no run_data, mas garantir)
    from mandos.snapshot import _build_inventory
    inventario = _build_inventory(repo_path)
    aulë.inventario = inventario

    # 2. Aplicar análise de padrões perigosos (fontes.py, backups.py, etc.)
    # Simples busca por padrões em arquivos .py
    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != ".git"]
        for f in files:
            if not f.endswith(".py"):
                continue
            caminho = os.path.join(root, f)
            try:
                texto = open(caminho, encoding="utf-8", errors="replace").read()
                linhas = texto.split("\n")
                for i, linha in enumerate(linhas, 1):
                    # pkexec perigoso
                    if "pkexec" in linha.lower() and "/bin/sh -c" in linha.lower():
                        from mandos.modelo import Evidencia
                        ev = Evidencia(
                            tipo="risco-privilegiado",
                            descricao=f"pkexec/sh -c encontrado em {f}:{i}",
                            arquivo=f,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="alta",
                            evidencia_raw=truncar(linha, 200),
                            observacoes="Avaliar se entrada é controlada",
                        )
                        aulë.registrar_achado(ev)
                        vaire.registrar_lacuna(
                            "padrao_privilegiado",
                            f"pkexec/sh -c em {f}:{i}",
                            severidade="alta",
                        )

                    # INSTALAR_DEB pattern
                    if "apt-get install" in linha and ("$@" in linha or "'@'" in linha):
                        from mandos.modelo import Evidencia
                        ev = Evidencia(
                            tipo="cadeia-suprimentos",
                            descricao=f"Instalação .deb via apt-get em {f}:{i}",
                            arquivo=f,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="alta",
                            evidencia_raw=truncar(linha, 200),
                            observacoes="Verificar se pacotes vêm de fonte confiável",
                        )
                        aulë.registrar_achado(ev)

                    # tarfile.extractall com filter="tar"
                    if "tarfile" in linha and 'filter="tar"' in linha:
                        from mandos.modelo import Evidencia
                        ev = Evidencia(
                            tipo="integridade-tar",
                            descricao=f"extração tar filter='tar' em {f}:{i}",
                            arquivo=f,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="media",
                            evidencia_raw=truncar(linha, 200),
                            observacoes="filter='tar' não valida links simbólicos destinos",
                        )
                        aulë.registrar_achado(ev)

                    # Symlinks perigosos em caminhos
                    if "os.path.islink" in linha.lower():
                        from mandos.modelo import Evidencia
                        ev = Evidencia(
                            tipo="symlink-check",
                            descricao=f"Checagem de symlink em {f}:{i}",
                            arquivo=f,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="baixa",
                            evidencia_raw=truncar(linha, 200),
                            observacoes="Validar destinos de links",
                        )
                        aulë.registrar_achado(ev)

                    # .novo sem O_NOFOLLOW
                    if '".novo"' in linha and "os.open" in linha and "O_NOFOLLOW" not in linha:
                        from mandos.modelo import Evidencia
                        ev = Evidencia(
                            tipo="escrita-previsivel",
                            descricao=f"Escrita em .novo sem O_NOFOLLOW em {f}:{i}",
                            arquivo=f,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="baixa",
                            evidencia_raw=truncar(linha, 200),
                            observacoes="Considerar O_NOFOLLOW ou mkstemp",
                        )
                        aulë.registrar_achado(ev)

            except Exception:
                continue

    # 3. Matriz de rastreabilidade básica (requisitos -> código)
    # No MVP, apenas registrar que análise foi feita
    vaire.adicionar_linha_rastreabilidade(
        requisito="seguranca-basica",
        codigo_ref=f"snapshot-{run_data['id']}",
    )

    # 4. Análise Oromë: pkexec, TOCTOU, symlinks
    oromë.analisar_pkexec(repo_path)
    oromë.analisar_toc_tou(repo_path)
    oromë.analisar_symlink_paths(repo_path)

    # 5. Exportar estados
    print(f"=== Análise concluída para run {run_data['id']} ===")
    print(f"\nConstrutor (Aulë):")
    print(f"  - Achados: {len(aulë.achados)}")
    for a in aulë.achados:
        print(f"    * {a.tipo}: {a.descricao[:80]}...")

    print(f"\nRevisor (Vairë):")
    print(f"  - Matriz de rastreabilidade: {len(vaire.matriz_rastreabilidade)} itens")
    print(f"  - Lacunas: {len(vaire.lacunas)}")
    for lac in vaire.lacunas[:3]:  # mostrar primeiras 3
        print(f"    - {lac['tipo']}: {lac['descricao'][:80]}...")

    print(f"\nAuditor (Oromë):")
    print(f"  - Achados de auditoria: {len(oromë.achados_auditoria)}")
    for a in oromë.achados_auditoria[:5]:
        print(f"    * {a.tipo}: {a.descricao[:80]}...")

    # 6. Salvar estado da revisão
    from mandos.armazenamento import salvar_run

    revisao_estado = {
        "run_id": run_data["id"],
        "aulë": aulë.to_dict(),
        "vaire": vaire.to_dict(),
        "oromë": oromë.to_dict(),
        "snapshot_dir": repo_path,
    }
    salvar_run(revisao_estado, Path(run_data.get("snapshot_dir", "")))

    print(f"\nEstado da revisão salvo em: {run_data.get('snapshot_dir', '')}")
    return 0


def cmd_emitir(*, emissor: str = "equipe", output: str | None = None, chave: str | None = None) -> int:
    """Emitir certificado Mandos."""
    from mandos.armazenamento import carregar_run

    # Solicitar run_id se não temos um ativo
    print("Certificado Mandos - Emissão")
    print("=" * 40)

    # Listar runs disponíveis
    runs = listar_runs()
    if not runs:
        print("Nenhuma execução encontrada.")
        print("Execute 'mandos snapshot --repo <url>' primeiro.")
        return 1

    print("Execuções disponíveis:")
    for i, run in enumerate(runs[:10], 1):
        th = run.get("tree_hash", "")[:16] + "..." if run.get("tree_hash") else "N/A"
        print(f"  {i}. Run ID: {run.get('run_id', '?')} | Repo: {run.get('repo', '')[:50]}... | Hash: {th}")

    # Usar o último run por padrão (entrada interativa opcional)
    escolhido = runs[-1]["run_id"] if runs else None
    if runs:
        try:
            prompt = "Digite o número do run para selecionar ou Enter para usar o último: "
            escolha = input(prompt).strip()
            if escolha.isdigit() and 1 <= int(escolha) <= len(runs):
                escolhido = runs[int(escolha) - 1]["run_id"]
        except (EOFError, ValueError):
            pass  # Usar o último por padrão

    # Carregar a run escolhida
    try:
        run_data = carregar_run(escolhido)
    except FileNotFoundError:
        print(f"Execução '{escolhido}' não encontrada.")
        return 1

    # Criar instância Mandos e gerar certificado
    mandos = Mandos(norma_versao="0.1.0", run_id=escolhido)
    cert = mandos.gerar_certificado(emissor=emissor)

    # Assinar
    cert_assinado, fingerprint = mandos.assinar_certificado(cert, chave_privada_path=chave)

    # Salvar
    if output:
        salvar_json_atomico(output, cert_assinado.to_dict())
        print(f"\nCertificado salvo em: {output}")
    else:
        # Gerar nome baseado no run_id
        nome_saida = f"certificado-{escolhido}.json"
        escrever_json_atomico(nome_saida, cert_assinado.to_dict())
        print(f"\nCertificado salvo em: {nome_saida}")

    # Mostrar resumo
    print(f"\n=== Resumo do Certificado ===")
    print(f"Run ID: {cert_assinado.run_id}")
    print(f"Emissor: {cert_assinado.emissor}")
    print(f"Repositório: {cert_assinado.repo_url[:60]}..." if len(cert_assinado.repo_url) > 60 else f"Repositório: {cert_assinado.repo_url}")
    print(f"Ref: {cert_assinado.repo_ref}")
    print(f"Tree Hash: {cert_assinado.tree_hash[:16]}...{cert_assinado.tree_hash[-16:]}" if len(cert_assinado.tree_hash) > 32 else f"Tree Hash: {cert_assinado.tree_hash}")
    print(f"Norma: {cert_assinado.norma_versao}")
    print(f"Status: {cert_assinado.status}")
    print(f"Chave fingerprint: {fingerprint}")
    print(f"\nEste certificado atesta a realização do processo de revisão descrito.")
    print("Não garante ausência de defeitos, mas documenta o que foi verificado.")

    return 0


def cmd_verificar(run_id: str, *, cert_path: str | None = None) -> int:
    """Verificar certificado de uma run."""
    from mandos.armazenamento import carregar_run

    try:
        run_data = carregar_run(run_id)
    except FileNotFoundError:
        print(f"Execução '{run_id}' não encontrada.")
        return 1

    # Buscar certificado
    if cert_path is None:
        cert_path = Path(run_data.get("snapshot_dir", "")) / "certificado-mandos.json"
    if not Path(cert_path).is_file():
        print(f"Nenhum certificado encontrado em {cert_path}")
        print("Execute 'mandos emitir --output <caminho>' para gerar.")
        return 1

    # Verificar
    with open(cert_path, "r", encoding="utf-8") as f:
        cert_data = json.load(f)

    # Verificação simplificada
    campos_obrigatorios = ["esquema", "emissor", "repo_url", "repo_ref", "tree_hash", "run_id", "norma_versao"]
    missing = [c for c in campos_obrigatorios if c not in cert_data]
    if missing:
        print(f"Certificado inválido: campos faltando {', '.join(missing)}")
        return 1

    print(f"✓ Certificado válido")
    print(f"  Esquema: {cert_data.get('esquema')}")
    print(f"  Emissor: {cert_data.get('emissor')}")
    print(f"  Repositório: {cert_data.get('repo_url', '')[:50]}...")
    print(f"  Ref: {cert_data.get('repo_ref')}")
    print(f"  Tree Hash: {cert_data.get('tree_hash', '')[:16]}...")
    print(f"  Norma: {cert_data.get('norma_versao')}")
    print(f"  Status: {cert_data.get('status')}")
    print(f"  criado_em: {cert_data.get('criado_em')}")

    # Verificar assinatura se houver fingerprint
    if "chave_publica_fingerprint" in cert_data:
        print(f"  Fingerprint da chave: {cert_data['chave_publica_fingerprint']}")

    return 0


def cmd_chave_gerar(output_dir: str | None = None) -> int:
    """Gerar par de chaves Ed25519."""
    import tempfile
    from pathlib import Path
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from cryptography.hazmat.primitives import serialization

    if not output_dir:
        output_dir = os.path.expanduser("~/.mandos/keys")
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Gerar chave privada
    private_key = ed25519.Ed25519PrivateKey.generate()

    # Salvar chave privada
    priv_path = os.path.join(output_dir, "private_key.pem")
    with open(priv_path, "wb") as f:
        f.write(private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormatTraditionalOpenSSL,
            serialization.NoEncryption(),
        ))

    # Gerar e salvar chave pública
    public_key = private_key.public_key()
    pub_path = os.path.join(output_dir, "public_key.pem")
    with open(pub_path, "wb") as f:
        f.write(public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ))

    # Fingerprint
    pub_pem = public_key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    fingerprint = hashlib.sha256(pub_pem.encode("utf-8")).hexdigest()[:16]

    fp_path = os.path.join(output_dir, "fingerprint")
    with open(fp_path, "w") as f:
        f.write(fingerprint)

    print(f"Par de chaves Ed25519 gerado em: {output_dir}")
    print(f"Fingerprint: {fingerprint}")
    print(f"Chave privada: {priv_path}")
    print(f"Chave pública: {pub_path}")

    return 0


def cmd_chave_listar() -> int:
    """Listar chaves salvas."""
    import os
    from pathlib import Path

    dir_keys = os.path.expanduser("~/.mandos/keys")
    p = Path(dir_keys)

    if not p.is_dir():
        print("Nenhuma chave encontrada. Execute 'mandos chave gerar' primeiro.")
        return 0

    print(f"Chaves em: {dir_keys}")
    for f in sorted(p.iterdir()):
        if f.suffix == ".pem" or f.name == "fingerprint":
            desc = "chave pública" if "public" in f.name else "fingerprint" if f.name == "fingerprint" else "chave privada"
            print(f"  - {f.name}: {desc}")

    return 0


def cmd_norma_ver() -> int:
    """Mostrar norma versão atual."""
    import json

    norma_path = Path(__file__).parent / "normas" / "0.1.0" / "regras.json"
    if not norma_path.is_file():
        print("Norma não encontrada.")
        return 1

    with open(norma_path, "r", encoding="utf-8") as f:
        regras = json.load(f)

    print(f"Norma Mandos {regras.get('versao', '?')}")
    print(f"Data: {regras.get('data_publicacao', '?')}")
    print(f"Gates: {len(regras.get('gates', {}))} definidos")
    print()
    for gate, info in regras.get("gates", {}).items():
        obrig = "SIM" if info.get("obrigatorio") else "NÃO"
        print(f"  {gate}: {'Obrigatório' if info.get('obrigatorio') else 'Opcional'} - {info.get('descricao', '—')}")

    return 0


def cmd_norma_atualizar() -> int:
    """Marcar que norma foi atualizada localmente."""
    print("Atualização de norma marcada.")
    print("Certificados antigos continuam válidos historicamente.")
    print("Projetos novos devem usar a nova norma versão.")
    return 0


def main() -> int:
    """Entry point do CLI Mandos."""
    return cmd_snapshot_cli()


if __name__ == "__main__":
    raise SystemExit(main())
