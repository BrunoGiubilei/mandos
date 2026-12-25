# SPDX-License-Identifier: MIT
"""Gerador mínimo de PDF (somente biblioteca padrão) para o certificado Mandos.

O PDF é uma representação legível; a validade criptográfica está no JSON canônico assinado.
"""

from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

_LARGURA_PAGINA = 595
_ALTURA_PAGINA = 842
_MARGEM = 46
_FONTE_NORMAL = "F1"
_FONTE_NEGRITO = "F2"

_SUBSTITUICOES = {
    "…": "...",
    "—": "-",
    "–": "-",
    "“": '"',
    "”": '"',
    "’": "'",
    "‘": "'",
    "•": "-",
    "→": "->",
    "✓": "OK",
}


def _sanitizar(texto: Any) -> str:
    s = str(texto)
    for de, para in _SUBSTITUICOES.items():
        s = s.replace(de, para)
    return s


def _escapar_pdf(texto: str) -> bytes:
    dados = _sanitizar(texto).encode("cp1252", errors="replace")
    saida = bytearray()
    for b in dados:
        if b in (0x28, 0x29, 0x5C):  # ( ) \
            saida.append(0x5C)
        if b == 0x0A or b == 0x0D:
            saida.append(0x20)
        else:
            saida.append(b)
    return bytes(saida)


def _quebrar(texto: Any, largura: int = 96) -> list[str]:
    linhas: list[str] = []
    for paragrafo in _sanitizar(texto).splitlines() or [""]:
        if not paragrafo:
            linhas.append("")
            continue
        linhas.extend(textwrap.wrap(paragrafo, width=largura, break_long_words=True) or [""])
    return linhas


def _linhas_certificado(cert: dict[str, Any]) -> list[tuple[str, str]]:
    """Retorna pares (estilo, texto); estilo: titulo, secao, negrito, normal."""
    linhas: list[tuple[str, str]] = []
    linhas.append(("titulo", "Certificado Mandos"))
    linhas.append(("normal", "Autodeclaração verificável do processo de revisão (Norma Mandos)"))
    linhas.append(("normal", ""))
    campos = [
        ("Esquema", cert.get("esquema", "")),
        ("Emissor", cert.get("emissor", "")),
        ("Revisor", cert.get("revisor", "")),
        ("Repositório", cert.get("repo_url", "")),
        ("Ref", cert.get("repo_ref", "")),
        ("Commit", cert.get("commit", "") or "N/A"),
        ("Tree Hash", cert.get("tree_hash", "")),
        ("Run ID", cert.get("run_id", "")),
        ("Norma", cert.get("norma_versao", "")),
        ("Ferramenta", cert.get("ferramenta_versao", "")),
        ("Criado em", cert.get("criado_em", "")),
        ("Status", cert.get("status", "")),
        ("Validade", cert.get("validade", "")),
        ("Válido até", cert.get("valido_ate", "") or "indeterminado"),
        ("Assinatura", cert.get("assinatura_tipo", "")),
        ("Fingerprint", cert.get("chave_publica_fingerprint", "")),
        ("Chave pública", "PEM Ed25519 incluída no certificado JSON"),
    ]
    for rotulo, valor in campos:
        linhas.append(("negrito", f"{rotulo}: {valor}"))

    linhas.append(("normal", ""))
    linhas.append(("secao", "Gates da norma"))
    gates = cert.get("gates") or {}
    for gid in sorted(gates.keys()):
        info = gates[gid] or {}
        status = "ATENDIDO" if info.get("atendido") else "PENDENTE"
        linhas.append(("negrito", f"{gid} [{status}] {info.get('descricao', '')}"))
        for ev in info.get("evidencias") or []:
            linhas.append(("normal", f"  - {ev}"))
        if not info.get("atendido") and info.get("pendencia"):
            linhas.append(("normal", f"  pendência: {info.get('pendencia')}"))

    linhas.append(("normal", ""))
    linhas.append(("secao", "Achados"))
    achados = cert.get("achados") or []
    if not achados:
        linhas.append(("normal", "Nenhum achado registrado."))
    for a in achados:
        linha = a.get("linha_inicial")
        local = f"{a.get('arquivo', '')}:{linha}" if linha else str(a.get("arquivo", ""))
        linhas.append(
            (
                "negrito",
                f"{a.get('id', '')} [{a.get('severidade', '')}] {a.get('tipo', '')} — {local}",
            )
        )
        linhas.append(("normal", f"  {a.get('descricao', '')}"))
        if a.get("evidencia_raw"):
            linhas.append(("normal", f"  evidência: {a.get('evidencia_raw')}"))
        if a.get("regra_id"):
            linhas.append(("normal", f"  origem: {a.get('origem', '')}"))
        if a.get("recomendacao"):
            linhas.append(("normal", f"  recomendação: {a.get('recomendacao')}"))

    linhas.append(("normal", ""))
    linhas.append(("secao", "Decisões humanas"))
    decisoes = cert.get("decisoes") or []
    if not decisoes:
        linhas.append(("normal", "Nenhuma decisão registrada."))
    for d in decisoes:
        linhas.append(
            (
                "negrito",
                f"{d.get('id', '')} — {d.get('achado_id', '')} — {d.get('decisao', '')} "
                f"(revisor: {d.get('revisor', '')}, {d.get('timestamp', '')})",
            )
        )
        linhas.append(("normal", f"  justificativa: {d.get('justificativa', '')}"))
        if d.get("severidade_ajustada"):
            linhas.append(("normal", f"  severidade ajustada: {d.get('severidade_ajustada')}"))

    linhas.append(("normal", ""))
    linhas.append(("secao", "Limitações e autodeclaração"))
    linhas.append(("normal", cert.get("limitacoes", "")))
    linhas.append(("normal", ""))
    linhas.append(("secao", "Verificação"))
    linhas.append(
        (
            "normal",
            "Este PDF é representação legível; a validade criptográfica está no JSON canônico assinado. "
            f"Verifique com: mandos verificar {cert.get('run_id', '')} --caminho <certificado.json>",
        )
    )
    linhas.append(("normal", f"Assinatura (base64): {cert.get('assinatura', '')[:120]}..."))

    # expande linhas com quebra
    resultado: list[tuple[str, str]] = []
    for estilo, texto in linhas:
        largura = 90 if estilo == "normal" else 78
        for parte in _quebrar(texto, largura):
            resultado.append((estilo, parte))
    return resultado


def _stream_pagina(itens: list[tuple[str, str, int]], pagina: int, total: int) -> bytes:
    partes = [b"BT\n"]
    for estilo, texto, y in itens:
        fonte = _FONTE_NEGRITO if estilo in ("titulo", "secao", "negrito") else _FONTE_NORMAL
        tamanho = {"titulo": 17, "secao": 12}.get(estilo, 9)
        partes.append(b"/" + fonte.encode("ascii") + b" " + str(tamanho).encode("ascii") + b" Tf\n")
        partes.append(b"1 0 0 1 " + str(_MARGEM).encode("ascii") + b" " + str(y).encode("ascii") + b" Tm\n")
        partes.append(b"(" + _escapar_pdf(texto) + b") Tj\n")
    rodape = f"Certificado Mandos — página {pagina} de {total}"
    partes.append(b"/F1 8 Tf\n")
    partes.append(b"1 0 0 1 " + str(_MARGEM).encode("ascii") + b" 24 Tm\n")
    partes.append(b"(" + _escapar_pdf(rodape) + b") Tj\n")
    partes.append(b"ET\n")
    return b"".join(partes)


def _montar_pdf(conteudos: list[bytes]) -> bytes:
    objetos: list[bytes] = []

    def add(obj: bytes) -> int:
        objetos.append(obj)
        return len(objetos)

    id_catalog = add(b"")  # placeholder
    id_pages = add(b"")  # placeholder
    id_font_normal = add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    id_font_bold = add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    )
    ids_paginas: list[int] = []
    for conteudo in conteudos:
        id_stream = add(
            b"<< /Length "
            + str(len(conteudo)).encode("ascii")
            + b" >>\nstream\n"
            + conteudo
            + b"\nendstream"
        )
        id_page = add(
            b"<< /Type /Page /Parent "
            + str(id_pages).encode("ascii")
            + b" 0 R /MediaBox [0 0 "
            + str(_LARGURA_PAGINA).encode("ascii")
            + b" "
            + str(_ALTURA_PAGINA).encode("ascii")
            + b"] /Resources << /Font << /F1 "
            + str(id_font_normal).encode("ascii")
            + b" 0 R /F2 "
            + str(id_font_bold).encode("ascii")
            + b" 0 R >> >> /Contents "
            + str(id_stream).encode("ascii")
            + b" 0 R >>"
        )
        ids_paginas.append(id_page)

    kids = b" ".join(str(i).encode("ascii") + b" 0 R" for i in ids_paginas)
    objetos[id_pages - 1] = (
        b"<< /Type /Pages /Kids [" + kids + b"] /Count " + str(len(ids_paginas)).encode("ascii") + b" >>"
    )
    objetos[id_catalog - 1] = (
        b"<< /Type /Catalog /Pages " + str(id_pages).encode("ascii") + b" 0 R >>"
    )

    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, obj in enumerate(objetos, 1):
        offsets.append(len(saida))
        saida.extend(f"{i} 0 obj\n".encode("ascii"))
        saida.extend(obj)
        saida.extend(b"\nendobj\n")
    xref_pos = len(saida)
    saida.extend(f"xref\n0 {len(objetos) + 1}\n".encode("ascii"))
    saida.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        saida.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    saida.extend(
        b"trailer\n<< /Size "
        + str(len(objetos) + 1).encode("ascii")
        + b" /Root "
        + str(id_catalog).encode("ascii")
        + b" 0 R >>\nstartxref\n"
        + str(xref_pos).encode("ascii")
        + b"\n%%EOF\n"
    )
    return bytes(saida)


def gerar_pdf(certificado: Any, caminho: str | Path) -> Path:
    """Gera PDF legível do certificado (dict ou CertificadoMandos)."""
    if hasattr(certificado, "to_dict"):
        cert = certificado.to_dict()
    elif isinstance(certificado, dict):
        cert = certificado
    else:
        raise TypeError("certificado deve ser dict ou CertificadoMandos")
    destino = Path(caminho).expanduser()
    destino.parent.mkdir(parents=True, exist_ok=True)

    linhas = _linhas_certificado(cert)
    # layout: primeira linha (título) com altura maior
    paginas: list[list[tuple[str, str, int]]] = []
    atual: list[tuple[str, str, int]] = []
    y = _ALTURA_PAGINA - _MARGEM
    for estilo, texto in linhas:
        altura = 22 if estilo == "titulo" else (16 if estilo == "secao" else 12)
        if y - altura < 46 and atual:
            paginas.append(atual)
            atual = []
            y = _ALTURA_PAGINA - _MARGEM
        atual.append((estilo, texto, y))
        y -= altura
    if atual:
        paginas.append(atual)

    total = len(paginas)
    conteudos = [_stream_pagina(itens, i, total) for i, itens in enumerate(paginas, 1)]
    dados = _montar_pdf(conteudos)
    destino.write_bytes(dados)
    try:
        destino.chmod(0o600)
    except OSError:
        pass
    return destino
