# SPDX-License-Identifier: MIT
"""Inventário estático de um snapshot (linguagens, arquivos, módulos, dependências)."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path
from typing import Any

from .arquivos import iterar_arquivos, ler_texto_seguro

EXTENSOES_LINGUAGEM = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".java": "java",
    ".cpp": "cpp",
    ".cxx": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
    ".hh": "cpp",
    ".h": "c",
    ".c": "c",
    ".cs": "csharp",
    ".php": "php",
    ".sh": "bash",
    ".bash": "bash",
    ".zsh": "zsh",
    ".lua": "lua",
    ".scala": "scala",
    ".kt": "kotlin",
    ".swift": "swift",
    ".m": "objective-c",
    ".mm": "objective-c",
    ".pl": "perl",
    ".r": "r",
    ".R": "r",
    ".sql": "sql",
    ".md": "markdown",
    ".html": "html",
    ".css": "css",
    ".json": "json",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
}

EXTENSOES_CODIGO = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".rb", ".java",
    ".cpp", ".cxx", ".cc", ".c", ".h", ".hpp", ".cs", ".php", ".sh",
    ".bash", ".zsh", ".lua", ".scala", ".kt", ".swift",
}

SHEBANG_LINGUAGEM = (
    ("python", "python"),
    ("bash", "bash"),
    ("sh", "bash"),
    ("zsh", "zsh"),
    ("node", "javascript"),
    ("ruby", "ruby"),
    ("perl", "perl"),
)

MANIFESTOS = {
    "requirements.txt": "pip",
    "requirements-dev.txt": "pip",
    "pyproject.toml": "pip",
    "setup.py": "pip",
    "environment.yml": "conda",
    "package.json": "npm",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "CMakeLists.txt": "cmake",
}

_DEP_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9_.\-]+\s*(?:\[[^\]]+\])?\s*(?:[<>=!~]=?[^\s#]+)?)")


def _detectar_shebang(caminho: Path) -> str | None:
    try:
        if caminho.is_symlink() or not caminho.is_file():
            return None
        with open(caminho, "rb") as f:
            primeira = f.readline(200).decode("utf-8", errors="replace")
    except OSError:
        return None
    if not primeira.startswith("#!"):
        return None
    for chave, lang in SHEBANG_LINGUAGEM:
        if re.search(rf"\b{re.escape(chave)}\b", primeira):
            return lang
    return None


def _achar_dependencias(rel: str, caminho: Path) -> dict[str, Any] | None:
    nome = Path(rel).name
    tipo = MANIFESTOS.get(nome)
    if nome.startswith("requirements") and nome.endswith(".txt"):
        tipo = "pip"
    if not tipo:
        return None
    itens: list[str] = []
    try:
        if nome.startswith("requirements") and nome.endswith(".txt"):
            texto = ler_texto_seguro(caminho) or ""
            for linha in texto.splitlines():
                linha = linha.split("#", 1)[0].strip()
                if not linha or linha.startswith("-"):
                    continue
                itens.append(linha)
        elif nome == "pyproject.toml":
            texto = ler_texto_seguro(caminho)
            if texto:
                dados = tomllib.loads(texto)
                projeto = dados.get("project", {})
                itens.extend(str(x) for x in projeto.get("dependencies", []) or [])
                for lista in (projeto.get("optional-dependencies", {}) or {}).values():
                    itens.extend(str(x) for x in (lista or []))
        elif nome == "setup.py":
            itens.append("(dependências não interpretadas estaticamente)")
        elif nome == "package.json":
            texto = ler_texto_seguro(caminho)
            if texto:
                dados = json.loads(texto)
                for chave in ("dependencies", "devDependencies", "peerDependencies"):
                    deps = dados.get(chave) or {}
                    if isinstance(deps, dict):
                        itens.extend(f"{k}@{v}" for k, v in deps.items())
        elif nome == "Cargo.toml":
            texto = ler_texto_seguro(caminho)
            if texto:
                dados = tomllib.loads(texto)
                for secao in ("dependencies", "dev-dependencies", "build-dependencies"):
                    deps = dados.get(secao) or {}
                    if isinstance(deps, dict):
                        itens.extend(str(k) for k in deps)
        elif nome == "go.mod":
            texto = ler_texto_seguro(caminho) or ""
            em_bloco = False
            for linha in texto.splitlines():
                s = linha.strip()
                if s.startswith("require ("):
                    em_bloco = True
                    continue
                if em_bloco and s == ")":
                    em_bloco = False
                    continue
                if s.startswith("require "):
                    itens.append(s[len("require "):].strip())
                elif em_bloco and s and not s.startswith("//"):
                    itens.append(s)
        elif nome == "environment.yml":
            texto = ler_texto_seguro(caminho) or ""
            for linha in texto.splitlines():
                s = linha.strip()
                if s.startswith("- ") and "=" in s and not s.startswith("- pip:"):
                    itens.append(s[2:].strip())
    except (ValueError, OSError, tomllib.TOMLDecodeError):
        itens.append("(manifesto inválido ou ilegível)")
    return {
        "arquivo": rel,
        "tipo": tipo,
        "itens": sorted(set(itens))[:200],
        "total_itens": len(set(itens)),
    }


def _eh_documentacao(rel: str) -> bool:
    baixo = rel.lower()
    return (
        baixo.startswith("docs/")
        or baixo.startswith("doc/")
        or Path(baixo).name.startswith("readme")
        or "adr" in baixo.split("/")[:-1]
        or re.search(r"(?:^|[/_.-])adrs?(?:[/_.-]|$)", baixo) is not None
        or "requisito" in baixo
        or "requirement" in baixo
        or "prompt" in baixo
    )


def _eh_teste(rel: str) -> bool:
    p = Path(rel)
    baixo = rel.lower()
    return (
        baixo.startswith("testes/")
        or baixo.startswith("tests/")
        or baixo.startswith("test/")
        or p.name.startswith("test_")
        or p.name.endswith("_test.py")
        or ".test." in p.name
        or ".spec." in p.name
    )


def construir_inventario(repo_dir: str | Path) -> dict[str, Any]:
    """Monta inventário estático sem executar nada do repositório."""
    raiz = Path(repo_dir)
    linguagens: dict[str, int] = {}
    arquivos: list[str] = []
    dependencias: list[dict[str, Any]] = []
    documentacao: list[str] = []
    testes: list[str] = []
    diretorios: set[str] = set()
    arquivos_raiz: list[str] = []

    total = 0
    for rel, caminho in iterar_arquivos(raiz, pular_ignorados=True):
        if caminho.is_symlink():
            continue
        total += 1
        arquivos.append(rel)
        partes = rel.split("/")
        if len(partes) > 1:
            diretorios.add(partes[0])
        else:
            arquivos_raiz.append(rel)
        ext = Path(rel).suffix.lower()
        lang = EXTENSOES_LINGUAGEM.get(ext)
        if not lang and caminho.is_file():
            lang = _detectar_shebang(caminho)
        if lang:
            linguagens[lang] = linguagens.get(lang, 0) + 1
        dep = _achar_dependencias(rel, caminho)
        if dep:
            dependencias.append(dep)
        if _eh_documentacao(rel):
            documentacao.append(rel)
        if _eh_teste(rel):
            testes.append(rel)

    return {
        "linguagens": dict(sorted(linguagens.items())),
        "arquivos": sorted(arquivos)[:500],
        "total_arquivos": total,
        "modulos": {
            "diretorios": sorted(diretorios),
            "arquivos_raiz": sorted(arquivos_raiz),
        },
        "dependencias": sorted(dependencias, key=lambda d: d["arquivo"]),
        "documentacao": sorted(documentacao),
        "testes": sorted(testes),
    }


def eh_arquivo_codigo(rel: str) -> bool:
    return Path(rel).suffix.lower() in EXTENSOES_CODIGO
