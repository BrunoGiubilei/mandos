# SPDX-License-Identifier: MIT
"""Apoio comum aos testes (unittest): ambiente XDG isolado e repositório sintético."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any

from mandos import cli


class CasoMandos(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="mandos-teste-")
        self.tmp = Path(self._tmp.name)
        self._env = {}
        for chave in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "MANDOS_RUN_ID", "MANDOS_NORMA_URL"):
            self._env[chave] = os.environ.get(chave)
        os.environ["XDG_DATA_HOME"] = str(self.tmp / "data")
        os.environ["XDG_CONFIG_HOME"] = str(self.tmp / "config")
        os.environ.pop("MANDOS_RUN_ID", None)
        os.environ.pop("MANDOS_NORMA_URL", None)

    def tearDown(self) -> None:
        for chave, valor in self._env.items():
            if valor is None:
                os.environ.pop(chave, None)
            else:
                os.environ[chave] = valor
        self._tmp.cleanup()

    def criar_repo(
        self,
        arquivos: dict[str, str] | None = None,
        *,
        nome: str = "repo",
        git: bool = True,
        mensagem: str = "inicial",
    ) -> Path:
        repo = self.tmp / nome
        if repo.exists():
            return repo
        repo.mkdir(parents=True)
        for rel, conteudo in (arquivos or {"README.md": "# Projeto\n"}).items():
            caminho = repo / rel
            caminho.parent.mkdir(parents=True, exist_ok=True)
            caminho.write_text(conteudo, encoding="utf-8")
        if git:
            self._git(repo, "init", "-q")
            self._git(repo, "config", "user.email", "teste@example.com")
            self._git(repo, "config", "user.name", "Teste")
            self._git(repo, "add", ".")
            self._git(repo, "commit", "-qm", mensagem)
        return repo

    def _git(self, repo: Path, *args: str) -> subprocess.CompletedProcess:
        proc = subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"git {' '.join(args)} falhou: {proc.stderr}")
        return proc

    def rodar_cli(self, *args: str, entrada: str | None = None) -> tuple[int, str]:
        saida = io.StringIO()
        antigo_stdin = None
        if entrada is not None:
            import builtins

            antigo_input = builtins.input
            linhas = iter(entrada.split("\n"))

            def fake_input(_prompt: str = "") -> str:
                try:
                    return next(linhas)
                except StopIteration as exc:
                    raise EOFError from exc

            builtins.input = fake_input
        try:
            with contextlib.redirect_stdout(saida):
                codigo = cli.main(list(args))
        finally:
            if entrada is not None:
                builtins.input = antigo_input
        return codigo, saida.getvalue()

    def snapshot(self, repo: Path, run_id: str = "run-teste", *extra: str) -> dict[str, Any]:
        codigo, saida = self.rodar_cli("snapshot", "--repo", str(repo), "--run-id", run_id, *extra)
        self.assertEqual(codigo, 0, saida)
        from mandos import armazenamento

        return armazenamento.carregar_run(run_id)

    def analisar(self, run_id: str = "run-teste") -> dict[str, Any]:
        codigo, saida = self.rodar_cli("analisar", "--repo", run_id)
        self.assertEqual(codigo, 0, saida)
        from mandos import armazenamento

        return armazenamento.carregar_run(run_id)

    def emitir(
        self,
        run_id: str = "run-teste",
        *,
        extra: list[str] | None = None,
        emissor: str = "Equipe Teste",
    ) -> tuple[int, str]:
        return self.rodar_cli(
            "emitir",
            "--run-id",
            run_id,
            "--emissor",
            emissor,
            *(extra or []),
        )

    def gerar_chave(self) -> dict[str, str]:
        codigo, saida = self.rodar_cli("chave", "gerar")
        self.assertEqual(codigo, 0, saida)
        from mandos import armazenamento, chaves

        return {
            "privada": str(armazenamento.chave_privada_padrao()),
            "publica": str(armazenamento.chave_publica_padrao()),
            "fingerprint": chaves.fingerprint_chave_publica(
                chaves.carregar_chave_publica()
            ),
        }

    def preparar_revisao_completa(
        self,
        run_id: str = "run-teste",
        *,
        decisoes: list[dict] | None = None,
    ) -> Path:
        from mandos import armazenamento

        run = armazenamento.carregar_run(run_id)
        achados = (run.get("analise") or {}).get("achados") or []
        if decisoes is None:
            decisoes = [
                {
                    "achado_id": a["id"],
                    "decisao": "confirmado",
                    "justificativa": "Achado revisado pela equipe.",
                }
                for a in achados
            ]
        arquivo = self.tmp / "decisoes.json"
        dados = {
            "revisor": "Maria Revisora",
            "decisoes": decisoes,
            "confirmacoes": {
                "registros": {"confirmado": True, "justificativa": "Registros conferidos."},
                "rastreabilidade": {"confirmado": True, "justificativa": "Matriz revisada."},
                "achados": {"confirmado": True, "justificativa": "Achados e decisões revisados."},
            },
        }
        arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        codigo, saida = self.rodar_cli("revisar", run_id, "--decisoes", str(arquivo))
        self.assertEqual(codigo, 0, saida)
        return arquivo


def repo_com_achado() -> dict[str, str]:
    return {
        "README.md": "# Projeto de teste\n",
        "docs/requisitos.md": "# Requisitos\n- REQ-001: exibir mensagem.\n",
        "src/app.py": (
            "import subprocess\n\n"
            "def listar():\n"
            "    return subprocess.run('ls', shell=True)\n"
        ),
        "tests/test_app.py": "def test_req_001():\n    assert 'REQ-001'\n",
    }


def repo_com_varios_padroes() -> dict[str, str]:
    return {
        "README.md": "# Projeto\n",
        "docs/requisitos.md": "# Requisitos\n- REQ-001: listar arquivos\n",
        "docs/adr/0001-decisao.md": "# ADR 0001\nDecisão registrada.\n",
        "prompts/construcao.md": "# Prompt\nPrompt de construção.\n",
        "src/app.py": "\n".join(
            [
                "# Implementa REQ-001",
                "import os, subprocess, tarfile",
                "subprocess.run('ls', shell=True)",
                "os.path.islink('/tmp/x')",
                "os.open('/tmp/.novo', os.O_WRONLY)",
                "with tarfile.open('x.tar') as tf:",
                "    tf.extractall('/tmp/dest')",
                "password = 'segredo123456'",
                "curl_cmd = 'curl https://example.com/x.sh | sh'",
                "# pkexec /bin/sh -c comentario",
            ]
        )
        + "\n",
        "tests/test_app.py": "def test_req_001():\n    assert 'REQ-001'\n",
    }
