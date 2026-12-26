#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Gera o site estático multilíngue do Mandos (pt-BR, en, es)."""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_FERRAMENTAS = Path(__file__).resolve().parent
DIR_RECURSOS = DIR_FERRAMENTAS / "site"
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from mandos import normas  # noqa: E402

REPO_URL = "https://github.com/BrunoGiubilei/mandos"
SITE_URL = "https://brunogiubilei.github.io/mandos/"

IDIOMAS = ("pt", "en", "es")
HREFLANG = {"pt": "pt-BR", "en": "en", "es": "es"}
RESPONSAVEL_GATE = {
    "G1": "ferramenta",
    "G2": "ferramenta",
    "G3": "pessoa",
    "G4": "pessoa",
    "G5": "pessoa",
    "G6": "ferramenta",
}
DOCUMENTOS = (
    "fluxo-revisao",
    "certificado",
    "exemplo-validacao",
    "limitacoes",
    "guia-uso",
    "interface-grafica",
    "arquitetura",
    "norma",
    "origem-e-referencias",
)

CSS = (DIR_RECURSOS / "estilo.css").read_text(encoding="utf-8")
JS = (DIR_RECURSOS / "tema.js").read_text(encoding="utf-8")
SCRIPT_INICIAL = (
    "(function(){try{var t=localStorage.getItem('mandos-tema');"
    "if(t==='claro'||t==='escuro'){document.documentElement.setAttribute('data-tema',t);}}"
    "catch(e){}document.documentElement.classList.add('js');})();"
)

FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
  <rect width="32" height="32" rx="6" fill="#11615a"/>
  <path d="M9.5 25V14.5a6.5 6.5 0 0 1 13 0V25" fill="none" stroke="#f5f2e9" stroke-width="2.2" stroke-linecap="round"/>
  <circle cx="16" cy="17.5" r="2" fill="#f5f2e9"/>
  <path d="M16 19.5v3.2" fill="none" stroke="#f5f2e9" stroke-width="2.2" stroke-linecap="round"/>
</svg>
"""


def carregar_textos(codigo: str) -> dict:
    caminho = DIR_RECURSOS / "idiomas" / f"{codigo}.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


def _ler_recurso(nome: str) -> str:
    texto = (DIR_RECURSOS / nome).read_text(encoding="utf-8")
    return re.sub(r"^\s*<\?xml[^>]*>\s*", "", texto).strip()


def renderizar_svg(nome: str, textos: dict) -> str:
    bruto = _ler_recurso(nome)
    diagramas = textos["diagramas"]

    def trocar(match: re.Match[str]) -> str:
        chave = match.group(1)
        if chave not in diagramas:
            raise KeyError(f"Chave de diagrama ausente: {chave}")
        return html.escape(diagramas[chave], quote=False)

    return re.sub(r"\{\{([a-z0-9_.]+)\}\}", trocar, bruto)


# ---------------------------------------------------------------------------
# Markdown mínimo (títulos, listas, tabelas, citações, código e checklist)
# ---------------------------------------------------------------------------

def _slug(texto: str) -> str:
    base = unicodedata.normalize("NFKD", texto)
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    return base or "secao"


def _texto_simples(texto: str) -> str:
    sem = re.sub(r"`([^`]+)`", r"\1", texto)
    sem = re.sub(r"\*\*([^*]+)\*\*", r"\1", sem)
    sem = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", sem)
    return sem


def _inline(texto: str) -> str:
    codigos: list[str] = []

    def guardar_codigo(match: re.Match[str]) -> str:
        codigos.append(f"<code>{match.group(1)}</code>")
        return f"\x00{len(codigos) - 1}\x00"

    s = html.escape(texto)
    s = re.sub(r"`([^`]+)`", guardar_codigo, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)

    def trocar_link(match: re.Match[str]) -> str:
        rotulo = match.group(1)
        url = html.unescape(match.group(2)).strip()
        if not re.match(r"^(https?://|mailto:|#|/|[A-Za-z0-9_.-]+(?:/|\.html|\.md|$))", url):
            return match.group(0)
        externo = url.startswith(("http://", "https://"))
        extra = ' rel="noopener"' if externo else ""
        return f'<a href="{html.escape(url, quote=True)}"{extra}>{rotulo}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", trocar_link, s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: codigos[int(m.group(1))], s)
    return s


def _e_separador_tabela(linha: str) -> bool:
    if "-" not in linha or "|" not in linha:
        return False
    return bool(re.match(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$", linha))


def _dividir_celulas(linha: str) -> list[str]:
    conteudo = linha.strip()
    if conteudo.startswith("|"):
        conteudo = conteudo[1:]
    if conteudo.endswith("|") and not conteudo.endswith("\\|"):
        conteudo = conteudo[:-1]
    celulas = re.split(r"(?<!\\)\|", conteudo)
    return [c.replace("\\|", "|").strip() for c in celulas]


def _inicio_bloco(linhas: list[str], indice: int) -> bool:
    linha = linhas[indice]
    if not linha.strip():
        return True
    if linha.strip().startswith("```"):
        return True
    if re.match(r"^#{1,4}\s+", linha):
        return True
    if re.match(r"^\s*[-*]\s+", linha) or re.match(r"^\s*\d+\.\s+", linha):
        return True
    if linha.lstrip().startswith(">"):
        return True
    if linha.strip() in ("---", "***"):
        return True
    return "|" in linha and indice + 1 < len(linhas) and _e_separador_tabela(linhas[indice + 1])


def markdown_para_html(md: str, titulos: list[tuple[int, str, str]] | None = None) -> str:
    linhas = md.splitlines()
    saida: list[str] = []
    i = 0
    tipo_lista: str | None = None
    em_code = False
    bloco_code: list[str] = []
    ids_usados: dict[str, int] = {}

    def fechar_lista() -> None:
        nonlocal tipo_lista
        if tipo_lista is not None:
            saida.append(f"</{tipo_lista}>")
            tipo_lista = None

    def abrir_lista(tipo: str) -> None:
        nonlocal tipo_lista
        if tipo_lista != tipo:
            fechar_lista()
            saida.append(f"<{tipo}>")
            tipo_lista = tipo

    while i < len(linhas):
        linha = linhas[i]

        if linha.strip().startswith("```"):
            fechar_lista()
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

        if not linha.strip():
            fechar_lista()
            i += 1
            continue

        m_heading = re.match(r"^(#{1,4})\s+(.*)$", linha)
        if m_heading:
            fechar_lista()
            nivel = len(m_heading.group(1))
            bruto = m_heading.group(2).strip()
            base = _slug(_texto_simples(bruto))
            contador = ids_usados.get(base, 0) + 1
            ids_usados[base] = contador
            ident = base if contador == 1 else f"{base}-{contador}"
            conteudo = _inline(bruto)
            saida.append(f'<h{nivel} id="{ident}">{conteudo}</h{nivel}>')
            if titulos is not None and nivel in (2, 3):
                titulos.append((nivel, ident, conteudo))
            i += 1
            continue

        if linha.lstrip().startswith(">"):
            fechar_lista()
            partes: list[str] = []
            while i < len(linhas) and linhas[i].lstrip().startswith(">"):
                partes.append(linhas[i].lstrip()[1:].strip())
                i += 1
            texto = " ".join(p for p in partes if p)
            saida.append(f"<blockquote><p>{_inline(texto)}</p></blockquote>")
            continue

        if "|" in linha and i + 1 < len(linhas) and _e_separador_tabela(linhas[i + 1]):
            fechar_lista()
            cabecalho = _dividir_celulas(linha)
            saida.append('<div class="tabela-rolavel"><table><thead><tr>')
            saida.extend(f"<th>{_inline(c)}</th>" for c in cabecalho)
            saida.append("</tr></thead><tbody>")
            i += 2
            while i < len(linhas) and linhas[i].strip() and "|" in linhas[i]:
                celulas = _dividir_celulas(linhas[i])
                saida.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in celulas) + "</tr>")
                i += 1
            saida.append("</tbody></table></div>")
            continue

        m_ul = re.match(r"^\s*[-*]\s+(.*)$", linha)
        m_ol = re.match(r"^\s*\d+\.\s+(.*)$", linha)
        if m_ul or m_ol:
            if m_ul:
                abrir_lista("ul")
                conteudo_item = m_ul.group(1)
                m_check = re.match(r"^\[([ xX])\]\s*(.*)$", conteudo_item)
                if m_check:
                    marcado = m_check.group(1).lower() == "x"
                    classe = "item-marcado" if marcado else "item-tarefa"
                    caixa = '<span class="marcador-tarefa marcado" aria-hidden="true"></span>' if marcado else (
                        '<span class="marcador-tarefa" aria-hidden="true"></span>'
                    )
                    saida.append(f'<li class="{classe}">{caixa}{_inline(m_check.group(2))}</li>')
                else:
                    saida.append(f"<li>{_inline(conteudo_item)}</li>")
            else:
                abrir_lista("ol")
                saida.append(f"<li>{_inline(m_ol.group(1))}</li>")
            i += 1
            continue

        if linha.strip() in ("---", "***"):
            fechar_lista()
            saida.append("<hr>")
            i += 1
            continue

        fechar_lista()
        paragrafo = [linha.strip()]
        i += 1
        while i < len(linhas) and not _inicio_bloco(linhas, i):
            paragrafo.append(linhas[i].strip())
            i += 1
        saida.append("<p>" + _inline(" ".join(paragrafo)) + "</p>")

    fechar_lista()
    if em_code:
        saida.append("<pre><code>" + html.escape("\n".join(bloco_code)) + "</code></pre>")
    return "\n".join(saida)


def remover_primeiro_h1(md: str) -> str:
    linhas = md.splitlines()
    for indice, linha in enumerate(linhas):
        if not linha.strip():
            continue
        if re.match(r"^#\s+", linha):
            return "\n".join(linhas[indice + 1 :]).lstrip("\n")
        break
    return md


# ---------------------------------------------------------------------------
# Casca comum das páginas
# ---------------------------------------------------------------------------

def _marca_svg() -> str:
    return (
        '<svg class="marca-simbolo" viewBox="0 0 32 32" aria-hidden="true" fill="none" '
        'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="26" height="26" rx="6" stroke-width="1.4"/>'
        '<path d="M10 24V14a6 6 0 0 1 12 0v10"/>'
        '<circle cx="16" cy="17" r="1.9" fill="currentColor" stroke="none"/>'
        '<path d="M16 19v3.5"/>'
        "</svg>"
    )


def _icone_sol() -> str:
    return (
        '<svg class="icone-tema icone-sol" viewBox="0 0 24 24" aria-hidden="true" fill="none" '
        'stroke="currentColor" stroke-width="1.6" stroke-linecap="round">'
        '<circle cx="12" cy="12" r="4"/>'
        '<path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'
        "</svg>"
    )


def _icone_lua() -> str:
    return (
        '<svg class="icone-tema icone-lua" viewBox="0 0 24 24" aria-hidden="true" fill="none" '
        'stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M20.8 13.6A8.4 8.4 0 0 1 10.4 3.2 8.5 8.5 0 1 0 20.8 13.6Z"/>'
        "</svg>"
    )


def _links_site(
    prefixo: str,
    *,
    na_home: bool = False,
    base_home: str | None = None,
    documentacao: str | None = None,
    normas_url: str | None = None,
    exemplo: str | None = None,
) -> dict[str, str]:
    inicio = "index.html" if na_home else (base_home or f"{prefixo}index.html")

    def ancora(nome: str) -> str:
        return f"#{nome}" if na_home else f"{inicio}#{nome}"

    return {
        "inicio": inicio,
        "problema": ancora("problema"),
        "como_funciona": ancora("como-funciona"),
        "aplicabilidade": ancora("aplicabilidade"),
        "comecar": ancora("comecar"),
        "documentacao": documentacao or f"{prefixo}documentacao/index.html",
        "normas": normas_url or f"{prefixo}normas/index.html",
        "exemplo": exemplo or f"{prefixo}documentacao/exemplo-validacao.html",
        "origem": f"{prefixo}documentacao/origem-e-referencias.html",
        "github": REPO_URL,
        "licenca": f"{REPO_URL}/blob/main/LICENSE",
        "norma_json": f"{prefixo}normas/index.json",
    }


def pagina(
    titulo: str,
    corpo: str,
    *,
    textos: dict,
    versao: str,
    prefixo: str,
    descricao: str,
    links_nav: dict[str, str],
    alternativas: dict[str, str],
    idioma_atual: str = "pt",
    secao_ativa: str | None = None,
    hreflang: dict[str, str] | None = None,
) -> str:
    nav_itens = [
        ("inicio", "inicio"),
        ("problema", "problema"),
        ("como_funciona", "como_funciona"),
        ("aplicabilidade", "aplicabilidade"),
        ("comecar", "comecar"),
        ("documentacao", "documentacao"),
        ("normas", "normas"),
    ]
    nav_html = "\n".join(
        f'<a href="{html.escape(links_nav[chave])}"'
        + (' aria-current="page"' if secao_ativa == chave else "")
        + f">{html.escape(textos['nav'][rotulo])}</a>"
        for chave, rotulo in nav_itens
    )
    idiomas_html = []
    for codigo in IDIOMAS:
        atual = ' aria-current="true"' if codigo == idioma_atual else ""
        idiomas_html.append(
            f'<a href="{html.escape(alternativas[codigo])}" hreflang="{HREFLANG[codigo]}" '
            f'lang="{HREFLANG[codigo]}" title="{html.escape(textos["idiomas"][codigo])}"{atual}>'
            f"{codigo.upper()}</a>"
        )
    hreflang_html = ""
    if hreflang:
        mapa = [
            ("pt-BR", hreflang.get("pt")),
            ("en", hreflang.get("en")),
            ("es", hreflang.get("es")),
            ("x-default", hreflang.get("pt")),
        ]
        hreflang_html = "\n".join(
            f'<link rel="alternate" hreflang="{codigo}" href="{html.escape(url, quote=True)}">'
            for codigo, url in mapa
            if url
        )
    rodape_links = textos["rodape"]["links"]
    return f"""<!DOCTYPE html>
<html lang="{textos['idioma']}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(titulo, quote=False)}</title>
<meta name="description" content="{html.escape(descricao, quote=True)}">
<meta name="theme-color" content="#f5f2e9" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#141816" media="(prefers-color-scheme: dark)">
<link rel="icon" type="image/svg+xml" href="{prefixo}favicon.svg">
{hreflang_html}
<script>{SCRIPT_INICIAL}</script>
<style>{CSS}</style>
</head>
<body>
<a class="pular" href="#conteudo">{html.escape(textos['nav']['pular'])}</a>
<header class="topo">
<div class="envoltura topo-interno">
<a class="marca" href="{html.escape(links_nav['inicio'])}" aria-label="Mandos">
{_marca_svg()}
<span class="marca-texto"><span class="marca-nome">Mandos</span><span class="marca-descricao">{html.escape(textos['marca']['descricao'])}</span></span>
</a>
<nav class="navegacao" aria-label="{html.escape(textos['nav']['rotulo_principal'])}">
{nav_html}
</nav>
<div class="acoes-topo">
<nav class="seletor-idioma" aria-label="{html.escape(textos['idiomas']['rotulo'])}">
{''.join(idiomas_html)}
</nav>
<button type="button" class="alternar-tema" aria-label="{html.escape(textos['tema']['alternar_para_escuro'])}" title="{html.escape(textos['tema']['alternar_para_escuro'])}" data-rotulo-para-claro="{html.escape(textos['tema']['alternar_para_claro'])}" data-rotulo-para-escuro="{html.escape(textos['tema']['alternar_para_escuro'])}">
{_icone_sol()}
{_icone_lua()}
</button>
</div>
</div>
</header>
<main id="conteudo">
{corpo}
</main>
<footer class="rodape">
<div class="envoltura">
<div class="rodape-grade">
<div>
<div class="rodape-marca">{_marca_svg()}Mandos</div>
<p>{html.escape(textos['rodape']['descricao'])}</p>
</div>
<div>
<h2>{html.escape(rodape_links and textos['rodape']['conteudo_titulo'])}</h2>
<ul>
<li><a href="{html.escape(links_nav['inicio'])}">{html.escape(rodape_links['visao'])}</a></li>
<li><a href="{html.escape(links_nav['documentacao'])}">{html.escape(rodape_links['docs'])}</a></li>
<li><a href="{html.escape(links_nav['normas'])}">{html.escape(rodape_links['normas'])}</a></li>
<li><a href="{html.escape(links_nav['exemplo'])}">{html.escape(rodape_links['exemplo'])}</a></li>
<li><a href="{html.escape(links_nav['origem'])}">{html.escape(rodape_links['origem'])}</a></li>
</ul>
</div>
<div>
<h2>{html.escape(textos['rodape']['projeto_titulo'])}</h2>
<ul>
<li><a href="{html.escape(links_nav['github'])}">{html.escape(rodape_links['github'])}</a></li>
<li><a href="{html.escape(links_nav['licenca'])}">{html.escape(rodape_links['licenca'])}</a></li>
<li><a href="{html.escape(links_nav['norma_json'])}">{html.escape(rodape_links['norma_json'])}</a></li>
</ul>
</div>
</div>
<div class="rodape-fim">
<span>{html.escape(textos['rodape']['fim'].format(versao=versao))}</span>
<span>pt · en · es</span>
</div>
</div>
</footer>
<script>{JS}</script>
</body>
</html>
"""


def _figura(numero: str, titulo: str, svg: str, legenda: str) -> str:
    return f"""<figure class="figura-tecnica">
<figcaption><span class="fig-numero">{html.escape(numero)}</span><span>{html.escape(titulo)}</span></figcaption>
{svg}
<p class="legenda">{html.escape(legenda)}</p>
</figure>"""


def _terminal(textos: dict) -> str:
    linhas: list[str] = []
    for bloco in textos["uso"]["comandos"]:
        linhas.append(f'<span class="t-com"># {html.escape(bloco["comentario"])}</span>')
        for comando in bloco["linhas"]:
            linhas.append(f'<span class="t-prompt">$</span> {html.escape(comando)}')
        linhas.append("")
    corpo = "\n".join(linhas).rstrip()
    return (
        '<div class="terminal">'
        f'<div class="terminal-topo"><span>{html.escape(textos["uso"]["terminal_arquivo"])}</span>'
        f'<span>{html.escape(textos["uso"]["terminal_nota"])}</span></div>'
        f'<pre class="terminal-corpo">{corpo}</pre>'
        "</div>"
    )


# ---------------------------------------------------------------------------
# Homepage
# ---------------------------------------------------------------------------

def _gate_descricao(textos: dict, regras: dict, gate_id: str) -> str:
    info = (regras.get("gates") or {}).get(gate_id) or {}
    if textos["idioma"] == "pt-BR" and info.get("descricao"):
        return str(info["descricao"])
    return str(textos["gates"]["descricoes"].get(gate_id) or info.get("descricao") or "")


def _html_home(
    textos: dict,
    *,
    versao: str,
    atual: str,
    regras: dict,
    versoes: list[str],
    prefixo: str,
    links_nav: dict[str, str],
) -> str:
    fig_fluxo = _figura(
        textos["figuras"]["fluxo_num"],
        textos["figuras"]["fluxo_titulo"],
        renderizar_svg("fluxo.svg", textos),
        textos["figuras"]["fluxo_legenda"],
    )
    fig_papeis = _figura(
        textos["figuras"]["papeis_num"],
        textos["figuras"]["papeis_titulo"],
        renderizar_svg("papeis.svg", textos),
        textos["figuras"]["papeis_legenda"],
    )
    fig_verif = _figura(
        textos["figuras"]["verif_num"],
        textos["figuras"]["verif_titulo"],
        renderizar_svg("verificacao.svg", textos),
        textos["figuras"]["verif_legenda"],
    )

    meta_html = "".join(f"<li>{html.escape(item)}</li>" for item in textos["hero"]["meta"])
    pontos_html = "".join(
        f'<div class="ponto"><span class="ponto-num">{indice:02d}</span>'
        f"<h3>{html.escape(p['titulo'])}</h3><p>{html.escape(p['texto'])}</p></div>"
        for indice, p in enumerate(textos["problema"]["pontos"], start=1)
    )

    gates_html_parts: list[str] = []
    tabela_gates: list[str] = []
    for gate_id in ("G1", "G2", "G3", "G4", "G5", "G6"):
        descricao = _gate_descricao(textos, regras, gate_id)
        tipo = RESPONSAVEL_GATE[gate_id]
        rotulo_tipo = textos["gates"]["responsaveis"][tipo]
        classe_tipo = "tipo-ferramenta" if tipo == "ferramenta" else "tipo-pessoa"
        gates_html_parts.append(
            '<div class="gate">'
            f'<div class="gate-topo"><span class="gate-id">{gate_id}</span>'
            f'<span class="gate-tipo {classe_tipo}">{html.escape(rotulo_tipo)}</span></div>'
            f"<p>{html.escape(descricao)}</p></div>"
        )
        tabela_gates.append(
            f"<tr><td><strong>{gate_id}</strong></td><td>{html.escape(descricao)}</td>"
            f"<td>{html.escape(rotulo_tipo)}</td></tr>"
        )
    gates_html = "".join(gates_html_parts)

    cenarios_html = "".join(
        f"<li><strong>{html.escape(c['titulo'])}</strong><span>{html.escape(c['texto'])}</span></li>"
        for c in textos["aplicabilidade"]["cenarios"]
    )
    negativos_html = "".join(
        f"<li>{html.escape(item)}</li>" for item in textos["aplicabilidade"]["negativos"]
    )
    prova_html = "".join(f"<li>{html.escape(item)}</li>" for item in textos["prova"]["prova"])
    limites_html = "".join(f"<li>{html.escape(item)}</li>" for item in textos["prova"]["limites"])

    links_lateral = "".join(
        f'<li><a href="{prefixo}documentacao/{html.escape(item["slug"])}.html">{html.escape(item["rotulo"])}</a></li>'
        for item in textos["uso"]["lateral_links"]
    )

    acoes_norma = textos["norma"]["acoes"]
    changelog_traduzido = textos["norma"].get("changelog") or {}
    changelog_itens: list[str] = []
    for item in regras.get("changelog") or []:
        versao_item = str(item.get("versao", ""))
        notas_item = changelog_traduzido.get(versao_item) or item.get("notas", "")
        changelog_itens.append(
            f"<li><strong>{html.escape(versao_item)}</strong> · "
            f"{html.escape(str(item.get('data', '')))} — {html.escape(str(notas_item))}</li>"
        )
    changelog_html = "".join(changelog_itens)
    origem = textos["problema"]["origem"]
    origem_html = (
        '<div class="nota inspiracao-origem">'
        f'<p><strong>{html.escape(origem["rotulo"])}.</strong> '
        f'{html.escape(origem["texto"])} '
        f'<a href="{html.escape(links_nav["origem"])}">{html.escape(origem["link"])}</a>.</p>'
        "</div>"
    )
    notas_norma = textos["norma"].get("notas") or str(regras.get("notas", ""))
    nota_idioma = ""
    if textos["idioma"] != "pt-BR":
        nota_idioma = f'<p class="nota" style="margin-top:1.2rem">{html.escape(textos["norma"]["nota_idioma"])}</p>'

    comecar = textos["comecar"]
    passos_html = "".join(
        f"<li><h3>{html.escape(passo['titulo'])}</h3>"
        f"<p>{html.escape(passo['texto'])}</p>"
        f"<pre class=\"bloco-comando\"><code>{html.escape(chr(10).join(passo['comando']))}</code></pre>"
        "</li>"
        for passo in comecar["passos"]
    )
    requisitos_html = "".join(
        f"<li>{html.escape(item)}</li>" for item in comecar["requisitos"]
    )
    nota_argumentos = ""
    if textos["uso"].get("nota_argumentos"):
        nota_argumentos = (
            f'<p class="nota-argumentos">{html.escape(textos["uso"]["nota_argumentos"])}</p>'
        )

    return f"""
<section class="hero">
<div class="envoltura hero-grade">
<div>
<p class="rotulo">{html.escape(textos['hero']['rotulo'].format(versao=versao))}</p>
<h1>{textos['hero']['titulo']}</h1>
<p class="hero-sub">{html.escape(textos['hero']['subtitulo'])}</p>
<div class="hero-acoes">
<a class="botao botao-primario" href="{prefixo}normas/{html.escape(atual)}/norma.html">{html.escape(textos['hero']['acao_primaria'].format(versao=atual))}</a>
<a class="botao" href="#como-funciona">{html.escape(textos['hero']['acao_secundaria'])}</a>
<a class="botao" href="{html.escape(links_nav['github'])}" rel="noopener">{html.escape(textos['hero']['acao_github'])}</a>
</div>
<p class="hero-publico">{html.escape(textos['hero']['publico'])}</p>
<p class="hero-aviso">{html.escape(textos['hero']['aviso'])}</p>
<ul class="hero-meta">{meta_html}</ul>
</div>
<div>{fig_fluxo}</div>
</div>
</section>

<section class="secao secao-alt" id="problema">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['problema']['rotulo'])}</p><h2>{html.escape(textos['problema']['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(textos['problema']['intro'])}</p>
</header>
<div class="problema-grade">{pontos_html}</div>
{origem_html}
</div>
</section>

<section class="secao" id="como-funciona">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['gates']['rotulo'])}</p><h2>{html.escape(textos['gates']['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(textos['gates']['intro'])}</p>
</header>
<div class="gates-grade">{gates_html}</div>
<div class="papeis-grade">
{fig_papeis}
<div class="nota"><p><strong>{html.escape(textos['gates']['nota_titulo'])}</strong> {html.escape(textos['gates']['nota'])}</p><p style="margin-top:.6rem">{html.escape(textos['gates']['nota_alerta'])}</p></div>
</div>
</div>
</section>

<section class="secao secao-alt" id="aplicabilidade">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['aplicabilidade']['rotulo'])}</p><h2>{html.escape(textos['aplicabilidade']['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(textos['aplicabilidade']['intro'])}</p>
</header>
<div class="aplicabilidade-grade">
<div>
<h3 class="subtitulo">{html.escape(textos['aplicabilidade']['positivo_titulo'])}</h3>
<ul class="lista-cenarios">{cenarios_html}</ul>
</div>
<div class="bloco-negativa">
<h3 class="subtitulo">{html.escape(textos['aplicabilidade']['negativo_titulo'])}</h3>
<ul class="lista-negativa">{negativos_html}</ul>
</div>
</div>
</div>
</section>

<section class="secao" id="certificado">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['prova']['rotulo'])}</p><h2>{html.escape(textos['prova']['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(textos['prova']['intro'])}</p>
</header>
<div class="prova-grade">
<div class="prova-coluna">
<h3>{_marca_svg()}{html.escape(textos['prova']['prova_titulo'])}</h3>
<ul class="lista-prova">{prova_html}</ul>
</div>
<div class="prova-coluna limites">
<h3>{html.escape(textos['prova']['limites_titulo'])}</h3>
<ul class="lista-prova">{limites_html}</ul>
</div>
</div>
{fig_verif}
<div class="acoes-linha"><a class="botao" href="{prefixo}documentacao/limitacoes.html">{html.escape(textos['prova']['link_limitacoes'])}</a></div>
</div>
</section>

<section class="secao secao-alt" id="comecar">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(comecar['rotulo'])}</p><h2>{html.escape(comecar['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(comecar['intro'])}</p>
</header>
<div class="comecar-grade">
<ol class="comecar-passos">{passos_html}</ol>
<aside class="cartao-lateral comecar-requisitos">
<h3>{html.escape(comecar['requisitos_titulo'])}</h3>
<ul class="lista-requisitos">{requisitos_html}</ul>
<h3>{html.escape(comecar['depois_titulo'])}</h3>
<p>{html.escape(comecar['depois'])}</p>
</aside>
</div>
</div>
</section>

<section class="secao" id="uso">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['uso']['rotulo'])}</p><h2>{html.escape(textos['uso']['titulo'])}</h2></div>
<p class="secao-intro">{html.escape(textos['uso']['intro'])}</p>
</header>
<div class="uso-grade">
{_terminal(textos)}
<aside class="cartao-lateral">
<h3>{html.escape(textos['uso']['lateral_titulo'])}</h3>
<p>{html.escape(textos['uso']['lateral_texto'])}</p>
<ul class="lista-links">{links_lateral}</ul>
<p style="margin-top:1rem;font-size:.82rem">{html.escape(textos['uso']['lateral_nota'])}</p>
</aside>
</div>
{nota_argumentos}
</div>
</section>

<section class="secao secao-alt" id="norma">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['norma']['rotulo'])}</p><h2>{html.escape(textos['norma']['titulo'].format(versao=atual))}</h2></div>
<p class="secao-intro">{html.escape(textos['norma']['intro'])}</p>
</header>
<div class="norma-destaque">
<div>
<dl class="ficha">
<dt>{html.escape(textos['norma']['fichas']['versao'])}</dt><dd>{html.escape(atual)}</dd>
<dt>{html.escape(textos['norma']['fichas']['publicacao'])}</dt><dd>{html.escape(str(regras.get('data_publicacao', '—')))}</dd>
<dt>{html.escape(textos['norma']['fichas']['esquema'])}</dt><dd>{html.escape(str(regras.get('esquema_certificado', '—')))}</dd>
<dt>{html.escape(textos['norma']['fichas']['ferramenta'])}</dt><dd>{html.escape(str(regras.get('ferramenta_minima', '—')))}</dd>
</dl>
<p>{html.escape(str(notas_norma))}</p>
{nota_idioma}
<div class="acoes-linha">
<a class="botao botao-primario" href="{prefixo}normas/{html.escape(atual)}/norma.html">{html.escape(acoes_norma['ler'])}</a>
<a class="botao" href="{prefixo}normas/{html.escape(atual)}/checklist.html">{html.escape(acoes_norma['checklist'])}</a>
<a class="botao" href="{prefixo}normas/{html.escape(atual)}/regras.json">{html.escape(acoes_norma['regras'])}</a>
<a class="botao" href="{prefixo}normas/index.html">{html.escape(acoes_norma['todas'])}</a>
</div>
</div>
<div>
<div class="tabela-rolavel" style="margin-top:0">
<table>
<thead><tr><th>{html.escape(textos['norma']['tabela_gates'][0])}</th><th>{html.escape(textos['norma']['tabela_gates'][1])}</th><th>{html.escape(textos['norma']['tabela_gates'][2])}</th></tr></thead>
<tbody>{''.join(tabela_gates)}</tbody>
</table>
</div>
<h3 class="subtitulo" style="margin-top:1.4rem">{html.escape(textos['norma']['changelog_titulo'])}</h3>
<ul class="changelog">{changelog_html}</ul>
</div>
</div>
</div>
</section>
"""


# ---------------------------------------------------------------------------
# Documentação
# ---------------------------------------------------------------------------

def _html_docs_hub(textos: dict, *, link_documento) -> str:
    grupos_html: list[str] = []
    for grupo in textos["docs"]["grupos"]:
        cartoes: list[str] = []
        for slug in grupo["slugs"]:
            meta = textos["docs"]["documentos"][slug]
            if slug == "origem-e-referencias":
                meta_grupo = textos["docs"]["meta_contexto"]
            elif slug in (
                "fluxo-revisao",
                "certificado",
                "exemplo-validacao",
                "limitacoes",
            ):
                meta_grupo = textos["docs"]["meta_processo"]
            else:
                meta_grupo = textos["docs"]["meta_ferramenta"]
            anotacao_idioma = textos["docs"].get("idioma_destino") or ""
            sufixo_idioma = (
                f' <span class="doc-idioma">({html.escape(anotacao_idioma)})</span>'
                if anotacao_idioma
                else ""
            )
            cartoes.append(
                f'<a class="doc-cartao" href="{link_documento(slug)}">'
                f'<span class="doc-meta">{html.escape(meta_grupo)}</span>'
                f"<h3>{html.escape(meta['titulo'])}{sufixo_idioma}</h3>"
                f"<p>{html.escape(meta['descricao'])}</p></a>"
            )
        grupos_html.append(
            f'<div class="docs-grupo"><h2 class="subtitulo">{html.escape(grupo["titulo"])}</h2>'
            f'<div class="docs-grade">{"".join(cartoes)}</div></div>'
        )
    return f"""
<section class="secao">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['docs']['rotulo'])}</p><h1 class="titulo-pagina">{html.escape(textos['docs']['titulo'])}</h1></div>
<p class="secao-intro">{html.escape(textos['docs']['intro'])}</p>
</header>
{''.join(grupos_html)}
</div>
</section>
"""


def _html_docs_artigo(
    textos: dict,
    *,
    slug: str,
    corpo_md: str,
    titulos: list[tuple[int, str, str]],
) -> str:
    html_md = markdown_para_html(corpo_md, titulos)
    itens_lateral = []
    for doc_slug in DOCUMENTOS:
        meta = textos["docs"]["documentos"][doc_slug]
        atual = ' aria-current="page"' if doc_slug == slug else ""
        itens_lateral.append(
            f'<li><a href="{doc_slug}.html"{atual}>{html.escape(meta["titulo"])}</a></li>'
        )
    sumario = "".join(
        f'<li class="sumario-nivel-{nivel}"><a href="#{ident}">{conteudo}</a></li>'
        for nivel, ident, conteudo in titulos
    )
    sumario_html = ""
    if sumario:
        sumario_html = (
            f'<h2>{html.escape(textos["paginas"]["docs_sumario_titulo"])}</h2>'
            f'<ul>{sumario}</ul>'
        )
    meta_doc = textos["docs"]["documentos"][slug]
    return f"""
<div class="envoltura">
<nav class="migalhas" aria-label="Trilha">
<a href="../index.html">{html.escape(textos['paginas']['migalhas_inicio'])}</a><span aria-hidden="true">/</span>
<a href="index.html">{html.escape(textos['paginas']['migalhas_documentacao'])}</a><span aria-hidden="true">/</span>
<span aria-current="page">{html.escape(meta_doc['titulo'])}</span>
</nav>
<div class="layout-artigo">
<aside class="lateral-doc">
<h2>{html.escape(textos['paginas']['docs_lateral_titulo'])}</h2>
<ul>{''.join(itens_lateral)}</ul>
{sumario_html}
</aside>
<article class="conteudo">
{html_md}
</article>
</div>
</div>
"""


# ---------------------------------------------------------------------------
# Normas
# ---------------------------------------------------------------------------

def _norma_ficha(textos: dict, regras: dict) -> str:
    campos = [
        ("versao", str(regras.get("versao", "—"))),
        ("publicacao", str(regras.get("data_publicacao", "—"))),
        ("esquema", str(regras.get("esquema_certificado", "—"))),
        ("ferramenta", str(regras.get("ferramenta_minima", "—"))),
    ]
    linhas = "".join(
        f"<dt>{html.escape(textos['norma']['fichas'][chave])}</dt><dd>{html.escape(valor)}</dd>"
        for chave, valor in campos
    )
    return f'<dl class="ficha">{linhas}</dl>'


def _html_norma_documento(
    textos: dict,
    *,
    versao: str,
    atual: str,
    regras: dict,
    versoes: list[str],
    tipo: str,
    corpo_md: str,
) -> str:
    titulo_pagina = (
        textos["paginas"]["norma_h1"].format(versao=versao)
        if tipo == "norma"
        else textos["paginas"]["checklist_h1"].format(versao=versao)
    )
    rotulo = (
        textos["paginas"]["norma_doc_rotulo"]
        if tipo == "norma"
        else textos["paginas"]["checklist_doc_rotulo"]
    )
    selo = f' <span class="norma-selo">{html.escape(textos["paginas"]["normas_vigente"])}</span>' if versao == atual else ""
    abas = [
        ("norma.html", "norma", textos["paginas"]["normas_links"]["norma"]),
        ("checklist.html", "checklist", textos["paginas"]["normas_links"]["checklist"]),
        ("regras.json", "regras", textos["paginas"]["normas_links"]["regras"]),
        ("regras_estaticas.json", "estaticas", textos["paginas"]["normas_links"]["estaticas"]),
    ]
    abas_html = "".join(
        f'<a href="{href}"' + (' aria-current="page"' if chave == tipo else "") + f">{html.escape(rotulo_aba)}</a>"
        for href, chave, rotulo_aba in abas
    )
    versoes_itens = "".join(
        f'<li><a href="../{v}/norma.html">{html.escape(textos["paginas"]["abrir_norma"].format(versao=v))}'
        + (" ★" if v == atual else "")
        + "</a></li>"
        for v in reversed(versoes)
    )
    docs_itens = "".join(
        f'<li><a href="{href}"' + (' aria-current="page"' if chave == tipo else "") + f">{html.escape(rotulo_aba)}</a></li>"
        for href, chave, rotulo_aba in abas[:2]
    )
    html_md = markdown_para_html(corpo_md)
    return f"""
<div class="envoltura">
<nav class="migalhas" aria-label="Trilha">
<a href="../../index.html">{html.escape(textos['paginas']['migalhas_inicio'])}</a><span aria-hidden="true">/</span>
<a href="../index.html">{html.escape(textos['paginas']['migalhas_normas'])}</a><span aria-hidden="true">/</span>
<span aria-current="page">{html.escape(titulo_pagina)}</span>
</nav>
<div class="layout-artigo">
<aside class="lateral-doc">
<h2>{html.escape(textos['paginas']['normas_lateral_titulo'])}</h2>
<ul>{versoes_itens}</ul>
<h2>{html.escape(textos['paginas']['normas_docs_titulo'])}</h2>
<ul>{docs_itens}</ul>
</aside>
<article class="conteudo">
<p class="rotulo">{html.escape(rotulo)}</p>
<h1>{html.escape(titulo_pagina)}{selo}</h1>
{_norma_ficha(textos, regras)}
<nav class="abas-norma" aria-label="{html.escape(textos['paginas']['normas_docs_titulo'])}">{abas_html}</nav>
{html_md}
</article>
</div>
</div>
"""


def _html_normas_indice(textos: dict, *, atual: str, versoes: list[str], regras_por_versao: dict[str, dict]) -> str:
    itens: list[str] = []
    for versao in reversed(versoes):
        regras = regras_por_versao[versao]
        selo = (
            f' <span class="norma-selo">{html.escape(textos["paginas"]["normas_vigente"])}</span>'
            if versao == atual
            else ""
        )
        meta = textos["paginas"]["normas_publicada"].format(data=regras.get("data_publicacao", "—"))
        links = textos["paginas"]["normas_links"]
        itens.append(
            f'<li><div class="lista-normas-topo"><strong>{html.escape(textos["paginas"]["norma_h1"].format(versao=versao))}</strong>{selo}'
            f'<span class="lista-normas-meta">{html.escape(meta)}</span></div>'
            f'<div class="lista-normas-links">'
            f'<a href="{versao}/norma.html">{html.escape(links["norma"])}</a>'
            f'<a href="{versao}/checklist.html">{html.escape(links["checklist"])}</a>'
            f'<a href="{versao}/regras.json">{html.escape(links["regras"])}</a>'
            f'<a href="{versao}/regras_estaticas.json">{html.escape(links["estaticas"])}</a>'
            "</div></li>"
        )
    return f"""
<section class="secao">
<div class="envoltura">
<header class="secao-cabecalho">
<div><p class="rotulo">{html.escape(textos['paginas']['migalhas_normas'])}</p><h1 class="titulo-pagina">{html.escape(textos['paginas']['normas_titulo'])}</h1></div>
<p class="secao-intro">{html.escape(textos['paginas']['normas_intro'])}</p>
</header>
<ul class="lista-normas">{''.join(itens)}</ul>
<p style="margin-top:1.5rem" class="secao-intro">{html.escape(textos['docs']['nota_normas_pt'])}</p>
</div>
</section>
"""


# ---------------------------------------------------------------------------
# Geração
# ---------------------------------------------------------------------------

def gerar_site(saida: Path | None = None) -> Path:
    destino = (saida or (RAIZ / "site")).expanduser().resolve()
    destino.mkdir(parents=True, exist_ok=True)
    versoes = normas.versoes_embarcadas()
    atual = normas.versao_atual()
    regras_por_versao = {v: normas.carregar_regras(v) for v in versoes}
    regras = regras_por_versao[atual]
    textos_por_idioma = {codigo: carregar_textos(codigo) for codigo in IDIOMAS}
    pt = textos_por_idioma["pt"]

    (destino / "favicon.svg").write_text(FAVICON, encoding="utf-8")

    # --- Homepages: pt na raiz; en e es em subdiretórios ---
    for codigo in IDIOMAS:
        textos = textos_por_idioma[codigo]
        if codigo == "pt":
            prefixo = ""
            pasta = destino
            alternativas = {
                "pt": "index.html",
                "en": "en/index.html",
                "es": "es/index.html",
            }
            hreflang = {
                "pt": f"{SITE_URL}",
                "en": f"{SITE_URL}en/",
                "es": f"{SITE_URL}es/",
            }
            links_nav = _links_site(prefixo, na_home=True)
        else:
            prefixo = "../"
            pasta = destino / codigo
            pasta.mkdir(parents=True, exist_ok=True)
            alternativas = {
                "pt": "../index.html",
                "en": "index.html" if codigo == "en" else "../en/index.html",
                "es": "index.html" if codigo == "es" else "../es/index.html",
            }
            hreflang = {
                "pt": f"{SITE_URL}",
                "en": f"{SITE_URL}en/",
                "es": f"{SITE_URL}es/",
            }
            links_nav = _links_site(prefixo, na_home=True, documentacao="documentacao/index.html")
        corpo = _html_home(
            textos,
            versao=atual,
            atual=atual,
            regras=regras,
            versoes=versoes,
            prefixo=prefixo,
            links_nav=links_nav,
        )
        (pasta / "index.html").write_text(
            pagina(
                textos["titulo_site"],
                corpo,
                textos=textos,
                versao=atual,
                prefixo=prefixo,
                descricao=textos["descricao"],
                links_nav=links_nav,
                alternativas=alternativas,
                idioma_atual=codigo,
                secao_ativa="inicio",
                hreflang=hreflang,
            ),
            encoding="utf-8",
        )

    # --- Documentação em português (páginas detalhadas) ---
    docs_dir = destino / "documentacao"
    docs_dir.mkdir(parents=True, exist_ok=True)
    links_docs = _links_site(
        "../",
        base_home="../index.html",
        documentacao="index.html",
        exemplo="exemplo-validacao.html",
    )
    alternativas_docs_pt = {
        "pt": "index.html",
        "en": "../en/documentacao/index.html",
        "es": "../es/documentacao/index.html",
    }
    hreflang_docs = {
        "pt": f"{SITE_URL}documentacao/",
        "en": f"{SITE_URL}en/documentacao/",
        "es": f"{SITE_URL}es/documentacao/",
    }
    for slug in DOCUMENTOS:
        md_path = RAIZ / "docs" / f"{slug}.md"
        corpo_md = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
        titulos: list[tuple[int, str, str]] = []
        corpo = _html_docs_artigo(pt, slug=slug, corpo_md=corpo_md, titulos=titulos)
        meta_doc = pt["docs"]["documentos"][slug]
        alternativas_artigo = {
            "pt": f"{slug}.html",
            "en": "../en/documentacao/index.html",
            "es": "../es/documentacao/index.html",
        }
        (docs_dir / f"{slug}.html").write_text(
            pagina(
                f"{meta_doc['titulo']} — Mandos",
                corpo,
                textos=pt,
                versao=atual,
                prefixo="../",
                descricao=meta_doc["descricao"],
                links_nav=links_docs,
                alternativas=alternativas_artigo,
                idioma_atual="pt",
                secao_ativa="documentacao",
            ),
            encoding="utf-8",
        )
    corpo_hub_pt = _html_docs_hub(pt, link_documento=lambda slug: f"{slug}.html")
    (docs_dir / "index.html").write_text(
        pagina(
            pt["paginas"]["docs_titulo"],
            corpo_hub_pt,
            textos=pt,
            versao=atual,
            prefixo="../",
            descricao=pt["paginas"]["docs_descricao"],
            links_nav=links_docs,
            alternativas=alternativas_docs_pt,
            idioma_atual="pt",
            secao_ativa="documentacao",
            hreflang=hreflang_docs,
        ),
        encoding="utf-8",
    )

    # --- Hubs de documentação em inglês e espanhol ---
    for codigo in ("en", "es"):
        textos = textos_por_idioma[codigo]
        pasta = destino / codigo / "documentacao"
        pasta.mkdir(parents=True, exist_ok=True)
        links = _links_site(
            "../../",
            base_home="../index.html",
            documentacao="index.html",
            normas_url="../../normas/index.html",
            exemplo="../../documentacao/exemplo-validacao.html",
        )
        alternativas = {
            "pt": "../../documentacao/index.html",
            "en": "index.html" if codigo == "en" else "../../en/documentacao/index.html",
            "es": "index.html" if codigo == "es" else "../../es/documentacao/index.html",
        }
        corpo = _html_docs_hub(textos, link_documento=lambda slug: f"../../documentacao/{slug}.html")
        corpo = (
            f'<div class="envoltura" style="padding-top:1.5rem"><p class="aviso-idioma">'
            f"{html.escape(textos['docs']['nota_docs_pt'])}</p></div>" + corpo
        )
        (pasta / "index.html").write_text(
            pagina(
                textos["paginas"]["docs_titulo"],
                corpo,
                textos=textos,
                versao=atual,
                prefixo="../../",
                descricao=textos["paginas"]["docs_descricao"],
                links_nav=links,
                alternativas=alternativas,
                idioma_atual=codigo,
                secao_ativa="documentacao",
                hreflang=hreflang_docs,
            ),
            encoding="utf-8",
        )

    # --- Normas em português (documentos oficiais versionados) ---
    normas_dir = destino / "normas"
    normas_dir.mkdir(parents=True, exist_ok=True)
    links_normas_indice = _links_site(
        "../",
        base_home="../index.html",
        documentacao="../documentacao/index.html",
        normas_url="index.html",
        exemplo="../documentacao/exemplo-validacao.html",
    )
    (normas_dir / "index.html").write_text(
        pagina(
            pt["paginas"]["normas_titulo"],
            _html_normas_indice(pt, atual=atual, versoes=versoes, regras_por_versao=regras_por_versao),
            textos=pt,
            versao=atual,
            prefixo="../",
            descricao=pt["paginas"]["normas_descricao"],
            links_nav=links_normas_indice,
            alternativas={
                "pt": "index.html",
                "en": "../en/index.html",
                "es": "../es/index.html",
            },
            idioma_atual="pt",
            secao_ativa="normas",
        ),
        encoding="utf-8",
    )
    indice_json = {
        "versao_atual": atual,
        "versoes": versoes,
        "url_base": f"{SITE_URL}normas/",
    }
    (normas_dir / "index.json").write_text(
        json.dumps(indice_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    links_normas_doc = _links_site(
        "../../",
        base_home="../../index.html",
        documentacao="../../documentacao/index.html",
        normas_url="../index.html",
        exemplo="../../documentacao/exemplo-validacao.html",
    )
    for versao in versoes:
        arqs = normas.arquivos_norma(versao)
        regras_v = regras_por_versao[versao]
        pasta = normas_dir / versao
        pasta.mkdir(parents=True, exist_ok=True)
        for tipo in ("norma", "checklist"):
            md_path = arqs[tipo]
            md = md_path.read_text(encoding="utf-8") if md_path.is_file() else ""
            md_sem_h1 = remover_primeiro_h1(md)
            corpo = _html_norma_documento(
                pt,
                versao=versao,
                atual=atual,
                regras=regras_v,
                versoes=versoes,
                tipo=tipo,
                corpo_md=md_sem_h1,
            )
            titulo_pagina = (
                pt["paginas"]["norma_h1"].format(versao=versao)
                if tipo == "norma"
                else pt["paginas"]["checklist_h1"].format(versao=versao)
            )
            (pasta / f"{tipo}.html").write_text(
                pagina(
                    f"{titulo_pagina} — Mandos",
                    corpo,
                    textos=pt,
                    versao=atual,
                    prefixo="../../",
                    descricao=pt["paginas"]["normas_descricao"],
                    links_nav=links_normas_doc,
                    alternativas={
                        "pt": f"{tipo}.html",
                        "en": "../../en/index.html",
                        "es": "../../es/index.html",
                    },
                    idioma_atual="pt",
                    secao_ativa="normas",
                ),
                encoding="utf-8",
            )
        if arqs["regras"].is_file():
            shutil.copy2(arqs["regras"], pasta / "regras.json")
        if arqs["regras_estaticas"].is_file():
            shutil.copy2(arqs["regras_estaticas"], pasta / "regras_estaticas.json")
    return destino


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera o site estático multilíngue das normas Mandos.")
    parser.add_argument("--saida", help="Diretório de saída (padrão: site/)")
    args = parser.parse_args(argv)
    destino = gerar_site(Path(args.saida) if args.saida else None)
    print(f"Site gerado em: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
