#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Gera o site estático autocontido da norma Mandos (sem JS obrigatório)."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from mandos import normas  # noqa: E402

CSS = """
body { font-family: system-ui, -apple-system, "Segoe UI", sans-serif; max-width: 920px; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1f2933; background: #fff; }
header { border-bottom: 1px solid #d9e2ec; margin-bottom: 1.5rem; padding-bottom: .75rem; }
h1, h2, h3 { line-height: 1.25; color: #102a43; }
a { color: #0b5fff; }
code, pre { background: #f0f4f8; border-radius: 4px; padding: .1rem .3rem; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
pre { padding: .8rem; overflow-x: auto; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
th, td { border: 1px solid #d9e2ec; padding: .4rem .6rem; text-align: left; }
th { background: #f0f4f8; }
.aviso { background: #fffbea; border: 1px solid #f0b429; padding: .8rem; border-radius: 4px; }
footer { margin-top: 2rem; border-top: 1px solid #d9e2ec; padding-top: .75rem; font-size: .9rem; color: #52606d; }
""".strip()


def _inline(texto: str) -> str:
    s = html.escape(texto)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def markdown_para_html(md: str) -> str:
    linhas = md.splitlines()
    saida: list[str] = []
    i = 0
    em_lista = False
    em_code = False
    bloco_code: list[str] = []
    while i < len(linhas):
        linha = linhas[i]
        if linha.strip().startswith("```"):
            if em_code:
                saida.append("<pre><code>" + html.escape("\n".join(bloco_code)) + "</code></pre>")
                bloco_code = []
                em_code = False
            else:
                em_code = True
            i += 1
            continue
        if em_code:
            bloco_code.append(linha)
            i += 1
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", linha)
        if m:
            if em_lista:
                saida.append("</ul>")
                em_lista = False
            nivel = len(m.group(1))
            saida.append(f"<h{nivel}>{_inline(m.group(2))}</h{nivel}>")
            i += 1
            continue
        # tabela markdown simples
        if "|" in linha and i + 1 < len(linhas) and re.match(r"^\s*\|?\s*:?-{3,}", linhas[i + 1]):
            if em_lista:
                saida.append("</ul>")
                em_lista = False
            cabecalho = [c.strip() for c in linha.strip().strip("|").split("|")]
            saida.append("<table><thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in cabecalho) + "</tr></thead><tbody>")
            i += 2
            while i < len(linhas) and "|" in linhas[i]:
                celulas = [c.strip() for c in linhas[i].strip().strip("|").split("|")]
                saida.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in celulas) + "</tr>")
                i += 1
            saida.append("</tbody></table>")
            continue
        m_item = re.match(r"^\s*[-*]\s+(.*)$", linha)
        if m_item:
            if not em_lista:
                saida.append("<ul>")
                em_lista = True
            item = re.sub(r"^\[([ xX])\]\s*", lambda mm: "[x] " if mm.group(1).lower() == "x" else "[ ] ", m_item.group(1))
            saida.append(f"<li>{_inline(item)}</li>")
            i += 1
            continue
        if em_lista and linha.strip() == "":
            saida.append("</ul>")
            em_lista = False
            i += 1
            continue
        if em_lista:
            saida.append("</ul>")
            em_lista = False
        if linha.strip():
            paragrafo = [linha.strip()]
            i += 1
            while i < len(linhas) and linhas[i].strip() and not re.match(r"^(#{1,3}\s|[-*]\s)", linhas[i]):
                paragrafo.append(linhas[i].strip())
                i += 1
            saida.append("<p>" + _inline(" ".join(paragrafo)) + "</p>")
            continue
        i += 1
    if em_lista:
        saida.append("</ul>")
    return "\n".join(saida)


def pagina(titulo: str, corpo: str, *, raiz_rel: str = "../..") -> str:
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titulo)}</title>
<style>{CSS}</style>
</head>
<body>
<header>
<a href="{raiz_rel}/index.html">Mandos</a> · <a href="{raiz_rel}/normas/index.html">Normas</a>
</header>
{corpo}
<footer>Mandos — evidências, revisão humana e certificação de processo (autodeclaração verificável).</footer>
</body>
</html>
"""


def gerar_site(saida: Path | None = None) -> Path:
    destino = (saida or (RAIZ / "site")).expanduser().resolve()
    destino.mkdir(parents=True, exist_ok=True)
    versoes = normas.versoes_embarcadas()
    atual = normas.versao_atual()

    # index principal
    corpo = f"""
<h1>Mandos</h1>
<p>Ferramenta local de evidências, revisão humana e certificação de processo para projetos de software.</p>
<p class="aviso">Versão vigente da norma: <strong>{html.escape(atual)}</strong>. Versões anteriores permanecem válidas historicamente.</p>
<ul>
<li><a href="normas/index.html">Normas Mandos</a></li>
<li><a href="normas/{html.escape(atual)}/norma.html">Norma {html.escape(atual)}</a></li>
<li><a href="normas/{html.escape(atual)}/checklist.html">Checklist {html.escape(atual)}</a></li>
<li><a href="normas/{html.escape(atual)}/regras.json">Regras JSON {html.escape(atual)}</a></li>
</ul>
"""
    (destino / "index.html").write_text(pagina("Mandos", corpo, raiz_rel="."), encoding="utf-8")

    # índice de normas + índice JSON para consulta de atualização
    normas_dir = destino / "normas"
    normas_dir.mkdir(parents=True, exist_ok=True)
    linhas = [
        "<h1>Normas Mandos</h1>",
        f"<p class=\"aviso\">Versão vigente: <strong>{html.escape(atual)}</strong>.</p>",
        "<ul>",
    ]
    for v in reversed(versoes):
        marca = " <strong>(vigente)</strong>" if v == atual else " (histórica)"
        linhas.append(
            f'<li><a href="{html.escape(v)}/norma.html">Norma {html.escape(v)}</a>{marca} — '
            f'<a href="{html.escape(v)}/checklist.html">checklist</a> · '
            f'<a href="{html.escape(v)}/regras.json">regras.json</a></li>'
        )
    linhas.append("</ul>")
    (normas_dir / "index.html").write_text(pagina("Normas Mandos", "\n".join(linhas), raiz_rel=".."), encoding="utf-8")
    indice_json = {
        "versao_atual": atual,
        "versoes": versoes,
        "url_base": "https://brunogiubilei.github.io/mandos/normas/",
    }
    (normas_dir / "index.json").write_text(
        json.dumps(indice_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    for versao in versoes:
        arqs = normas.arquivos_norma(versao)
        pasta = normas_dir / versao
        pasta.mkdir(parents=True, exist_ok=True)
        for chave in ("norma", "checklist"):
            md_path = arqs[chave]
            md = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
            corpo_norma = (
                f'<p><a href="../index.html">← Índice de normas</a> · '
                f'<a href="checklist.html">Checklist</a> · '
                f'<a href="regras.json">regras.json</a></p>'
                + markdown_para_html(md)
            )
            titulo = f"{chave.capitalize()} — Norma Mandos {versao}"
            (pasta / f"{chave}.html").write_text(pagina(titulo, corpo_norma, raiz_rel="../.."), encoding="utf-8")
        if arqs["regras"].is_file():
            shutil.copy2(arqs["regras"], pasta / "regras.json")
        if arqs["regras_estaticas"].is_file():
            shutil.copy2(arqs["regras_estaticas"], pasta / "regras_estaticas.json")
    return destino


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera site estático das normas Mandos.")
    parser.add_argument("--saida", help="Diretório de saída (padrão: site/)")
    args = parser.parse_args(argv)
    destino = gerar_site(Path(args.saida) if args.saida else None)
    print(f"Site gerado em: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
