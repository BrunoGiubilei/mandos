# SPDX-License-Identifier: MIT
"""Snapshot reproduzível e somente leitura de um repositório Git ou diretório local.

Garantias:
- nunca executa hooks, scripts ou submódulos do repositório analisado;
- clona remotos em bare temporário e extrai o commit via ``git archive`` com
  validação de caminhos e links simbólicos;
- calcula ``tree_hash`` SHA-256 determinístico do conteúdo extraído (exclui ``.git``);
- persiste a run em schema canônico com histórico append-only.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import secrets
import shutil
import subprocess
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any

from . import armazenamento, normas
from .inventario import construir_inventario
from .utilitarios import agora_iso, sha256_arquivo
from .versao import ESQUEMA_CERTIFICADO, VERSAO


def _is_git_dir(p: Path) -> bool:
    return (p / ".git").is_dir() or (p / ".git").is_symlink()


def _executar_git(args: list[str], *, cwd: Path | None = None, timeout: int = 120) -> subprocess.CompletedProcess[bytes]:
    env = dict(os.environ)
    env.setdefault("GIT_TERMINAL_PROMPT", "0")
    env.setdefault("GIT_CONFIG_NOSYSTEM", "1")
    try:
        return subprocess.run(
            ["git", *args],
            cwd=str(cwd) if cwd else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            env=env,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("git não encontrado no PATH; necessário para snapshots de repositórios.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"git excedeu o tempo limite ({timeout}s): {' '.join(args[:3])}") from exc


def _erro_git(proc: subprocess.CompletedProcess[bytes], contexto: str) -> str:
    saida = proc.stderr.decode("utf-8", errors="replace").strip()
    return f"{contexto} falhou (código {proc.returncode}): {saida or 'sem saída de erro'}"


def _validar_ref(ref: str | None) -> str | None:
    if ref is None:
        return None
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError("--ref vazio ou inválido.")
    ref = ref.strip()
    if ref.startswith("-") or "\x00" in ref or "\n" in ref:
        raise ValueError(f"--ref inválido: {ref!r}")
    return ref


def _resolver_commit_git_dir(git_dir: Path, ref: str | None) -> str:
    alvo = f"{ref or 'HEAD'}^{{commit}}"
    proc = _executar_git(["--git-dir", str(git_dir), "rev-parse", "--verify", alvo])
    if proc.returncode != 0:
        raise ValueError(_erro_git(proc, f"resolver ref {ref or 'HEAD'}"))
    return proc.stdout.decode("ascii", errors="replace").strip()


def _arquivar_git(git_dir: Path, commit: str) -> bytes:
    proc = _executar_git(["--git-dir", str(git_dir), "archive", "--format=tar", commit], timeout=180)
    if proc.returncode != 0:
        raise RuntimeError(_erro_git(proc, "git archive"))
    return proc.stdout


def _caminho_relativo_seguro(nome: str) -> PurePosixPath | None:
    nome = nome.replace("\\", "/")
    if not nome or nome.startswith("/"):
        return None
    p = PurePosixPath(nome)
    partes = [parte for parte in p.parts if parte not in ("", ".")]
    if not partes or any(parte == ".." for parte in partes):
        return None
    return PurePosixPath(*partes)


def _preparar_pais_seguro(alvo: Path, destino: Path) -> None:
    """Cria os diretórios pais recusando componentes que sejam symlink."""
    atual = destino
    for parte in alvo.relative_to(destino).parts[:-1]:
        atual = atual / parte
        if atual.is_symlink():
            raise ValueError(f"Caminho inseguro no snapshot (pai é symlink): {atual}")
        if atual.exists():
            if not atual.is_dir():
                raise ValueError(f"Caminho inseguro no snapshot (pai não é diretório): {atual}")
        else:
            atual.mkdir()


def _extrair_tar_seguro(dados: bytes, destino: Path) -> None:
    """Extrai tar do git archive sem permitir path traversal ou symlinks para fora."""
    destino.mkdir(parents=True, exist_ok=True)
    raiz_res = destino.resolve()
    with tarfile.open(fileobj=io.BytesIO(dados), mode="r:") as tf:
        for membro in tf.getmembers():
            rel = _caminho_relativo_seguro(membro.name)
            if rel is None:
                raise ValueError(f"Entrada de tar insegura: {membro.name!r}")
            alvo = destino / Path(*rel.parts)
            if membro.isdir():
                _preparar_pais_seguro(alvo, destino)
                if alvo.is_symlink():
                    raise ValueError(f"Diretório do tar substituiria symlink: {membro.name!r}")
                alvo.mkdir(parents=True, exist_ok=True)
                try:
                    os.chmod(alvo, (membro.mode & 0o777) | 0o700)
                except OSError:
                    pass
            elif membro.isfile():
                _preparar_pais_seguro(alvo, destino)
                if alvo.is_symlink() or alvo.is_dir():
                    raise ValueError(f"Arquivo do tar substituiria entrada existente: {membro.name!r}")
                origem = tf.extractfile(membro)
                if origem is None:
                    continue
                conteudo = origem.read()
                alvo.write_bytes(conteudo)
                try:
                    os.chmod(alvo, (membro.mode & 0o777) | 0o600)
                except OSError:
                    pass
            elif membro.issym():
                link = membro.linkname.replace("\\", "/")
                if not link or link.startswith("/"):
                    raise ValueError(f"Symlink absoluto proibido: {membro.name!r} -> {membro.linkname!r}")
                _preparar_pais_seguro(alvo, destino)
                resolvido = os.path.normpath(str(alvo.parent / link))
                if not (resolvido == str(raiz_res) or resolvido.startswith(str(raiz_res) + os.sep)):
                    raise ValueError(f"Symlink escapando do snapshot: {membro.name!r} -> {membro.linkname!r}")
                if alvo.exists() or alvo.is_symlink():
                    if alvo.is_dir() and not alvo.is_symlink():
                        raise ValueError(f"Symlink do tar substituiria diretório: {membro.name!r}")
                    alvo.unlink()
                os.symlink(link, alvo)
            elif membro.islnk():
                raise ValueError(f"Hardlink não suportado em snapshot: {membro.name!r}")


def _copiar_diretorio_seguro(origem: Path, destino: Path) -> None:
    """Copia diretório local comum sem seguir symlinks e sem copiar .git."""
    destino.mkdir(parents=True, exist_ok=True)
    raiz_res = destino.resolve()
    for dirpath, dirnames, filenames in os.walk(origem, followlinks=False):
        atual = Path(dirpath)
        rel_dir = atual.relative_to(origem)
        alvo_dir = destino / rel_dir
        alvo_dir.mkdir(parents=True, exist_ok=True)
        restantes: list[str] = []
        for nome in sorted(dirnames):
            if nome == ".git":
                continue
            src = atual / nome
            dst = alvo_dir / nome
            if src.is_symlink():
                link = os.readlink(src).replace("\\", "/")
                if not link.startswith("/"):
                    resolvido = os.path.normpath(str(dst.parent / link))
                    if resolvido == str(raiz_res) or resolvido.startswith(str(raiz_res) + os.sep):
                        if dst.exists() or dst.is_symlink():
                            dst.unlink()
                        os.symlink(link, dst)
                continue
            restantes.append(nome)
        dirnames[:] = restantes
        for nome in sorted(filenames):
            if nome == ".git":
                continue
            src = atual / nome
            dst = alvo_dir / nome
            if src.is_symlink():
                link = os.readlink(src).replace("\\", "/")
                if not link.startswith("/"):
                    resolvido = os.path.normpath(str(dst.parent / link))
                    if resolvido == str(raiz_res) or resolvido.startswith(str(raiz_res) + os.sep):
                        os.symlink(link, dst)
                continue
            if src.is_file():
                shutil.copy2(src, dst)


def _tree_hash(raiz: str | Path) -> str:
    """SHA-256 determinístico de diretórios, arquivos e symlinks (exclui .git).

    Formato: linhas ``tipo\\0caminho\\0conteudo\\n`` ordenadas por caminho, onde
    ``tipo`` é ``d`` (diretório), ``f`` (arquivo regular, com bit executável e
    SHA-256 do conteúdo) ou ``l`` (symlink, com o destino do link). Symlinks não
    são seguidos.
    """
    base = Path(raiz)
    entradas: list[tuple[str, str, str]] = []
    for dirpath, dirnames, filenames in os.walk(base, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        atual = Path(dirpath)
        for nome in dirnames:
            p = atual / nome
            rel = p.relative_to(base).as_posix()
            if p.is_symlink():
                entradas.append(("l", rel, os.readlink(p)))
            else:
                entradas.append(("d", rel, ""))
        for nome in filenames:
            if nome == ".git":
                continue
            p = atual / nome
            rel = p.relative_to(base).as_posix()
            if p.is_symlink():
                entradas.append(("l", rel, os.readlink(p)))
            elif p.is_file():
                executavel = "x" if os.access(p, os.X_OK) else "-"
                entradas.append(("f", rel, f"{executavel}:{sha256_arquivo(p)}"))
    entradas.sort(key=lambda e: e[1])
    h = hashlib.sha256()
    for tipo, rel, conteudo in entradas:
        h.update(tipo.encode("ascii"))
        h.update(b"\0")
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(conteudo.encode("utf-8"))
        h.update(b"\n")
    return h.hexdigest()


def _novo_run_id() -> str:
    env = os.environ.get("MANDOS_RUN_ID")
    if env:
        return armazenamento.validar_run_id(env)
    agora = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"run-{agora}-{secrets.token_hex(2)}"


def _clonar_bare(repo_url: str, destino_bare: Path) -> None:
    proc = _executar_git(
        ["clone", "--bare", "--no-local", "--quiet", repo_url, str(destino_bare)],
        timeout=180,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            _erro_git(proc, "clonar repositório")
            + " Verifique URL/permissões e credenciais Git/SSH já configuradas localmente."
        )


def snapshot(
    repo: str,
    *,
    ref: str | None = None,
    output_dir: Path | None = None,
    inventario_only: bool = False,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Cria snapshot reproduzível e persistente de um repositório/diretório."""
    if not repo or not str(repo).strip():
        raise ValueError("Informe --repo <url-ou-caminho-absoluto>.")
    ref = _validar_ref(ref)
    run_id = armazenamento.validar_run_id(run_id) if run_id else _novo_run_id()

    pasta_run = (
        Path(output_dir).expanduser().resolve() if output_dir else armazenamento.run_dir(run_id).resolve()
    )
    if (pasta_run / "run.json").exists():
        raise FileExistsError(
            f"Já existe run em {pasta_run}. Escolha outro --output ou --run-id."
        )
    if pasta_run.exists() and any(pasta_run.iterdir()):
        raise FileExistsError(f"Diretório de saída não está vazio: {pasta_run}")
    pasta_run_existia = pasta_run.exists()
    pasta_run.mkdir(parents=True, exist_ok=True)

    repo_path = Path(str(repo)).expanduser()
    eh_local = repo_path.is_absolute() and repo_path.exists()
    repo_url = str(repo)

    repo_dest = pasta_run / "repo"
    repo_local_path = ""
    commit = ""
    metodo = ""
    temp_bare: Path | None = None
    inventario: dict[str, Any] | None = None

    try:
        if eh_local:
            repo_path = repo_path.resolve()
            if not repo_path.is_dir():
                raise ValueError(f"--repo deve ser um diretório: {repo_path}")
            repo_url = repo_path.as_uri()
            repo_local_path = str(repo_path)
            if inventario_only:
                # somente inventário: não copia o repositório para a run
                repo_dest = repo_path
                if _is_git_dir(repo_path):
                    commit = _resolver_commit_git_dir(repo_path / ".git", ref)
                    metodo = "inventario-only (git)"
                elif ref:
                    raise ValueError("--ref exige um repositório Git local.")
                else:
                    metodo = "inventario-only (diretorio)"
            elif _is_git_dir(repo_path):
                commit = _resolver_commit_git_dir(repo_path / ".git", ref)
                _extrair_tar_seguro(_arquivar_git(repo_path / ".git", commit), repo_dest)
                metodo = "git-archive local"
            else:
                if ref:
                    raise ValueError("--ref exige um repositório Git local.")
                _copiar_diretorio_seguro(repo_path, repo_dest)
                metodo = "copia-segura local"
        else:
            temp_bare = Path(tempfile.mkdtemp(prefix=".bare-", dir=str(pasta_run)))
            try:
                _clonar_bare(str(repo), temp_bare / "repo.git")
                bare = temp_bare / "repo.git"
                commit = _resolver_commit_git_dir(bare, ref)
                _extrair_tar_seguro(_arquivar_git(bare, commit), repo_dest)
                metodo = "git-archive remoto"
            finally:
                if temp_bare and temp_bare.exists():
                    shutil.rmtree(temp_bare, ignore_errors=True)

        inventario = construir_inventario(repo_dest)
        tree_hash = _tree_hash(repo_dest)
        criado_em = agora_iso()

        run_data: dict[str, Any] = {
            "run_id": run_id,
            "criado_em": criado_em,
            "ferramenta_versao": VERSAO,
            "norma_versao": normas.versao_atual(),
            "esquema_certificado": ESQUEMA_CERTIFICADO,
            "snapshot": {
                "repo_url": repo_url,
                "repo_local_path": repo_local_path,
                "ref": ref or "HEAD",
                "commit": commit,
                "tree_hash": tree_hash,
                "snapshot_dir": str(repo_dest),
                "inventario_only": bool(inventario_only),
                "arquivos_total": inventario.get("total_arquivos", 0),
                "metodo": metodo,
            },
            "analise": {
                "inventario": inventario,
            },
            "revisao": {},
            "historico": [
                armazenamento.novo_evento(
                    "snapshot",
                    {"repo": repo_url, "ref": ref or "HEAD", "commit": commit, "tree_hash": tree_hash},
                )
            ],
        }
        armazenamento.salvar_run(run_data, pasta_run)
        return run_data
    except Exception:
        # evita deixar run pela metade em falha de clone/extração
        if pasta_run.exists() and not (pasta_run / "run.json").exists():
            if pasta_run_existia:
                for item in list(pasta_run.iterdir()):
                    if item.is_dir() and not item.is_symlink():
                        shutil.rmtree(item, ignore_errors=True)
                    else:
                        try:
                            item.unlink()
                        except OSError:
                            pass
            else:
                shutil.rmtree(pasta_run, ignore_errors=True)
        raise


def _sanitizar_repo_legado(*_args, **_kwargs):  # pragma: no cover - compatibilidade removida
    raise NotImplementedError("API antiga removida; use snapshot() ou cmd_snapshot_cli().")
