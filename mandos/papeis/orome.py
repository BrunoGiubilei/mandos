# SPDX-License-Identifier: MIT
"""Oromë — O Auditor.

Responsável por análise adversarial somente leitura:
- execução privilegiada (`pkexec`, `sudo`), TOCTOU/symlink, escrita previsível,
  rede/download, segredos, dependências e padrões perigosos;
- cada achado tem ID, tipo, severidade, arquivo/linha, evidência, recomendação
  e origem/regra versionada;
- achados são hipóteses para decisão humana, nunca veredito final.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from ..arquivos import iterar_arquivos, ler_texto_seguro
from ..modelo import Evidencia
from ..utilitarios import truncar

_LIMITE_LINHA = 220
_EXTENSOES_DOCUMENTACAO = {".md", ".markdown", ".rst", ".txt", ".adoc"}


def _ler_fonte(codigo_fonte: str | Path) -> list[tuple[str, str]]:
    """Aceita diretório, arquivo ou conteúdo textual e retorna (rotulo, texto)."""
    if isinstance(codigo_fonte, Path):
        if codigo_fonte.is_dir():
            fontes: list[tuple[str, str]] = []
            for rel, caminho in iterar_arquivos(codigo_fonte, pular_ignorados=True):
                texto = ler_texto_seguro(caminho)
                if texto is not None and rel.endswith((".py", ".sh", ".bash", ".js", ".ts")):
                    fontes.append((rel, texto))
            return fontes
        texto = ler_texto_seguro(codigo_fonte)
        return [(str(codigo_fonte), texto or "")]
    return [("<texto>", str(codigo_fonte))]


class Orome:
    """O Auditor — análise adversarial para descobrir riscos ocultos."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.achados_auditoria: list[Evidencia] = []
        self.historico_trocas: list[dict] = []

    def _seq_id(self) -> str:
        return f"achado-{len(self.achados_auditoria) + 1:04d}"

    def analisar_repo(self, repo_dir: str | Path, regras: list[dict[str, Any]]) -> list[Evidencia]:
        """Aplica regras estáticas versionadas em arquivos de texto do snapshot."""
        raiz = Path(repo_dir)
        if not raiz.is_dir():
            raise ValueError(f"Diretório de snapshot inválido: {repo_dir}")
        compiladas: list[tuple[dict[str, Any], re.Pattern, re.Pattern | None]] = []
        for regra in regras:
            try:
                padrao = re.compile(str(regra["padrao"]))
            except (KeyError, re.error) as exc:
                raise ValueError(f"Regra estática inválida {regra.get('id', '?')}: {exc}") from exc
            exclusao = None
            if regra.get("excluir_padrao"):
                try:
                    exclusao = re.compile(str(regra["excluir_padrao"]))
                except re.error as exc:
                    raise ValueError(f"excluir_padrao inválido na regra {regra.get('id', '?')}: {exc}") from exc
            compiladas.append((regra, padrao, exclusao))

        achados: list[Evidencia] = []
        for rel, caminho in iterar_arquivos(raiz, pular_ignorados=True):
            if caminho.is_symlink() or not caminho.is_file():
                continue
            texto = ler_texto_seguro(caminho)
            if texto is None:
                continue
            try:
                hash_arquivo = hashlib.sha256(caminho.read_bytes()).hexdigest()
            except OSError:
                hash_arquivo = ""
            linhas = texto.splitlines()
            sufixo = Path(rel).suffix.lower()
            for regra, padrao, exclusao in compiladas:
                extensoes = regra.get("extensoes")
                if extensoes:
                    if sufixo not in {str(e).lower() for e in extensoes}:
                        continue
                elif sufixo in _EXTENSOES_DOCUMENTACAO and not regra.get("incluir_documentacao"):
                    # documentação pode conter exemplos e comandos ilustrativos; regras podem optar por incluí-la
                    continue
                for i, linha in enumerate(linhas, 1):
                    if linha.lstrip().startswith("#") and not linha.lstrip().startswith("#!"):
                        continue
                    if padrao.search(linha) is None:
                        continue
                    if exclusao is not None and exclusao.search(linha):
                        continue
                    regra_id = str(regra.get("id", "REGRA-SEM-ID"))
                    regra_versao = str(regra.get("versao", "1"))
                    achado = Evidencia(
                        id="",
                        tipo=str(regra.get("tipo", "padrao")),
                        descricao=str(regra.get("descricao", "")),
                        arquivo=rel,
                        linha_inicial=i,
                        linha_final=i,
                        severidade=str(regra.get("severidade", "media")),
                        evidencia_raw=truncar(linha, _LIMITE_LINHA),
                        observacoes=str(regra.get("observacoes", "")),
                        recomendacao=str(regra.get("recomendacao", "")),
                        regra_id=regra_id,
                        regra_versao=regra_versao,
                        origem=f"regra:{regra_id}@{regra_versao}",
                        hash_arquivo=hash_arquivo,
                    )
                    achados.append(achado)

        achados.sort(key=lambda a: (a.arquivo, a.linha_inicial or 0, a.regra_id))
        for i, a in enumerate(achados, 1):
            a.id = f"achado-{i:04d}"
        self.achados_auditoria = achados
        return achados

    def analisar_pkexec(self, codigo_fonte: str | Path) -> list[Evidencia]:
        """Busca por pkexec/bin/sh -c em diretório, arquivo ou texto."""
        achados: list[Evidencia] = []
        padrao = re.compile(r"pkexec\s+/bin/sh\s+-c", re.IGNORECASE)
        for rotulo, texto in _ler_fonte(codigo_fonte):
            if padrao.search(texto) and isinstance(codigo_fonte, Path) and Path(codigo_fonte).is_dir() and not texto:
                continue
            for i, linha in enumerate(texto.splitlines(), 1):
                if padrao.search(linha):
                    ev = Evidencia(
                        id=f"aud-{len(achados) + 1:04d}",
                        tipo="risco-privilegiado",
                        descricao=f"Uso de pkexec/sh -c na linha {i}: risco de elevação se entrada for controlada",
                        arquivo=rotulo,
                        linha_inicial=i,
                        linha_final=i,
                        severidade="alta",
                        evidencia_raw=truncar(linha, _LIMITE_LINHA),
                        observacoes="Auditoria Oromë: verifique se entradas vêm de fontes confiáveis",
                        regra_id="PKEXEC-SH-001",
                        regra_versao="1",
                        origem="regra:PKEXEC-SH-001@1",
                    )
                    achados.append(ev)
        self.achados_auditoria.extend(achados)
        return achados

    def analisar_toc_tou(self, codigo_fonte: str | Path) -> list[Evidencia]:
        """Busca padrões TOCTOU (check-then-use) em arquivos/symlinks."""
        achados: list[Evidencia] = []
        padrao = re.compile(r"os\.path\.(?:islink|exists)\s*\(|shutil\.rmtree\s*\(", re.IGNORECASE)
        for rotulo, texto in _ler_fonte(codigo_fonte):
            for i, linha in enumerate(texto.splitlines(), 1):
                if padrao.search(linha):
                    ev = Evidencia(
                        id=f"aud-{len(achados) + 1:04d}",
                        tipo="toctou",
                        descricao=f"Possível TOCTOU na linha {i}: checagem/operação em caminho",
                        arquivo=rotulo,
                        linha_inicial=i,
                        linha_final=i,
                        severidade="media",
                        evidencia_raw=truncar(linha, _LIMITE_LINHA),
                        observacoes="Auditoria Oromë: validar se checagem e uso são atômicos",
                        regra_id="SYMLINK-TOCTOU-001",
                        regra_versao="1",
                        origem="regra:SYMLINK-TOCTOU-001@1",
                    )
                    achados.append(ev)
        self.achados_auditoria.extend(achados)
        return achados

    def analisar_symlink_paths(self, repo_dir: str | Path) -> list[Evidencia]:
        """Procura referências a caminhos sensíveis em arquivos do diretório/arquivo."""
        achados: list[Evidencia] = []
        perigosos = [("~/.local/share", "home directory backup"), ("/tmp", "temp directory"), ("/var/tmp", "var tmp")]
        for rotulo, texto in _ler_fonte(repo_dir):
            for i, linha in enumerate(texto.splitlines(), 1):
                for padrao, desc in perigosos:
                    if padrao in linha:
                        ev = Evidencia(
                            id=f"aud-{len(achados) + 1:04d}",
                            tipo="caminho-sensivel",
                            descricao=f"Referência a caminho sensível: {desc}",
                            arquivo=rotulo,
                            linha_inicial=i,
                            linha_final=i,
                            severidade="baixa",
                            evidencia_raw=truncar(linha, _LIMITE_LINHA),
                            observacoes="Auditoria Oromë: validar se caminho é intencional e protegido",
                            regra_id="CAMINHO-SENSIVEL-001",
                            regra_versao="1",
                            origem="regra:CAMINHO-SENSIVEL-001@1",
                        )
                        achados.append(ev)
                        break
        self.achados_auditoria.extend(achados)
        return achados

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "achados_auditoria": [a.to_dict() for a in self.achados_auditoria],
        }

    @staticmethod
    def from_dict(d: dict) -> "Orome":
        auditor = Orome(run_id=d.get("run_id", ""))
        auditor.achados_auditoria = [
            Evidencia.from_dict(a) if isinstance(a, dict) else a
            for a in d.get("achados_auditoria", []) or []
        ]
        return auditor


# Alias com nome acentuado usado em contextos de documentação/CLI.
Oromë = Orome
