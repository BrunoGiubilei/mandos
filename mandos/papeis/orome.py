# SPDX-License-Identifier: MIT
"""Oromë — O Auditor.

Responsável por:
- Análise adversarial: tentar ativamente quebrar premissas, fluxos e riscos;
- Procurar casos-limite, TOCTOU, permissões, cadeia de suprimentos;
- Gerar hipótese de risco com evidência;
- Apresentar achados para decisão humana (não emite veredito final).
"""

from __future__ import annotations

import re
from pathlib import Path

from ..modelo import Evidencia, json_canonico, hash_json
from ..utilitarios import rodar, sha256_arquivo, normalizar_relativo, truncar


class Oromë:
    """O Auditor — análise adversarial para descobrir riscos ocultos."""

    def __init__(self, run_id: str):
        self.run_id = run_id
        self.achados_auditoria: list[Evidencia] = []
        self.historico_trocas: list[dict] = []  # para detecção de TOCTOU

    def analisar_pkexec(self, codigo_fonte: str | Path) -> list[Evidencia]:
        """Busca por uso de pkexec / bin/sh -c com strings controladas pelo usuário."""
        achados: list[Evidencia] = []
        if isinstance(codigo_fonte, Path):
            codigo_fonte = codigo_fonte.read_text(encoding="utf-8", errors="replace")

        # Padrão perigoso: pkexec com /bin/sh -c e variáveis de controle
        padrao_pkexec = r"pkexec\s+/bin/sh\s+-c"
        if padrao_pkexec in codigo_fonte:
            # Extrair linhas relevantes
            linhas = codigo_fonte.split("\n")
            for i, linha in enumerate(linhas, 1):
                if "pkexec" in linha.lower() or "/bin/sh -c" in linha.lower():
                    achado = Evidencia(
                        tipo="risco-privilegiado",
                        descricao=f"Uso de pkexec/sh -c na linha {i}: risco de elevação se entrada for controlada",
                        arquivo=str(codigo_fonte) if isinstance(codigo_fonte, str) else str(codigo_fonte),
                        linha_inicial=i,
                        linha_final=i,
                        severidade="alta",
                        evidencia_raw=truncar(linha, 200),
                        observacoes="Auditoria Oromë: verifique se entradas vêm de fontes confiáveis",
                    )
                    self.achados_auditoria.append(achado)
                    achados.append(achado)

        return achados

    def analisar_toc_tou(self, codigo_fonte: str | Path) -> list[Evidencia]:
        """Busca por padrões TOCTOU (check-then-use) em arquivos/symlinks."""
        achados: list[Evidencia] = []
        if isinstance(codigo_fonte, Path):
            codigo_fonte = codigo_fonte.read_text(encoding="utf-8", errors="replace")

        # Padrões de checagem seguida de uso
        patterns = [
            (r"os\.path\.islink", "checagem de symlink seguido de operação"),
            (r"os\.path\.exists.*shutil\.rmtree", "exists check + rtree padrão"),
            (r"open\(.*, ?w", "open write após checagem"),
        ]

        for i, linha in enumerate(codigo_fonte.split("\n"), 1):
            for pattern, desc in patterns:
                if re.search(pattern, linha, re.IGNORECASE):
                    achado = Evidencia(
                        tipo="toctou",
                        descricao=f"Possível TOCTOU na linha {i}: {desc}",
                        arquivo=str(codigo_fonte) if isinstance(codigo_fonte, str) else str(codigo_fonte),
                        linha_inicial=i,
                        linha_final=i,
                        severidade="media",
                        evidencia_raw=truncar(linha, 200),
                        observacoes="Auditoria Oromë: validar se checagem e uso são atômicos",
                    )
                    self.achados_auditoria.append(achado)
                    achados.append(achado)

        return achados

    def analisar_symlink_paths(self, repo_dir: str | Path) -> list[Evidencia]:
        """Verifica se backups ou dados usam caminhos com symlinks perigosos."""
        achados: list[Evidencia] = []
        repo_path = Path(repo_dir)

        # Procurar por referências a ~/.local/share, ~/, /tmp em contextos de escrita
        texto = repo_path.read_text(encoding="utf-8", errors="replace") if repo_path.is_file() else ""

        # Palavras-chave perigosas em caminhos
        perigosos = [("~/.local/share", "home directory backup"), ("/tmp", "temp directory"), ("/var/tmp", "var tmp")]
        for padrao, desc in perigosos:
            if padrao in texto:
                achado = Evidencia(
                    tipo="caminho-sensivel",
                    descricao=f"Referência a caminho sensível: {desc}",
                    arquivo="fontes.py" if "backups" in desc else "config.py",
                    severidade="baixa",
                    evidencia_raw=padrao,
                    observacoes="Auditoria Oromë: validar se caminho é intencional e protegido",
                )
                self.achados_auditoria.append(achado)
                achados.append(achado)

        return achados

    def to_dict(self) -> dict:
        """Exporta o estado do Auditor."""
        return {
            "run_id": self.run_id,
            "achados_auditoria": [a.to_dict() for a in self.achados_auditoria],
        }

    @staticmethod
    def from_dict(d: dict) -> "Oromë":
        auditor = Oromë(run_id=d.get("run_id", ""))
        auditor.achados_auditoria = [
            # Minimal reconstruction
            {"tipo": a.get("tipo", ""), "descricao": a.get("descricao", "")}
            for a in d.get("achados_auditoria", [])
        ]
        return auditor
