# SPDX-License-Identifier: MIT
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from html.parser import HTMLParser

from apoio import CasoMandos, repo_com_achado
from mandos import armazenamento, normas


class _InspetorHtml(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.hrefs = []
        self.recursos = []
        self.labels = []

    def handle_starttag(self, tag, attrs):
        dados = dict(attrs)
        if "id" in dados:
            self.ids.append(dados["id"])
        if "aria-labelledby" in dados:
            self.labels.extend(dados["aria-labelledby"].split())
        if tag in ("a", "link") and "href" in dados:
            self.hrefs.append(dados["href"])
        if "src" in dados:
            self.hrefs.append(dados["src"])
            self.recursos.append((tag, dados["src"]))


class TestNorma(CasoMandos):
    def test_versoes_embarcadas_e_regras(self):
        self.assertIn("0.1.0", normas.versoes_embarcadas())
        self.assertEqual(normas.versao_atual(), "0.1.0")
        regras = normas.carregar_regras("0.1.0")
        self.assertEqual(sorted(regras["gates"].keys()), ["G1", "G2", "G3", "G4", "G5", "G6"])
        self.assertEqual(regras["esquema_certificado"], "mandos-certificado-0.1.0")
        estaticas = normas.carregar_regras_estaticas("0.1.0")
        ids = {r["id"] for r in estaticas["regras"]}
        self.assertIn("PKEXEC-SH-001", ids)
        self.assertTrue(all(r.get("versao") for r in estaticas["regras"]))
        with self.assertRaises(ValueError):
            normas.resolver_versao("9.9.9")

    def test_cli_norma_ver_e_listar(self):
        codigo, saida = self.rodar_cli("norma", "--ver")
        self.assertEqual(codigo, 0)
        self.assertIn("Norma Mandos 0.1.0", saida)
        self.assertIn("G1:", saida)
        self.assertIn("G6:", saida)
        codigo, saida = self.rodar_cli("norma", "--listar")
        self.assertEqual(codigo, 0)
        self.assertIn("0.1.0 (atual)", saida)
        codigo, saida = self.rodar_cli("norma", "--ver", "9.9.9")
        self.assertEqual(codigo, 1)
        self.assertIn("Norma desconhecida", saida)

    def test_verificar_atualizacao_com_file_url_e_offline(self):
        indice = self.tmp / "index.json"
        indice.write_text(json.dumps({"versao_atual": "0.2.0", "versoes": ["0.1.0", "0.2.0"]}), encoding="utf-8")
        info = normas.verificar_atualizacao(indice.as_uri())
        self.assertFalse(info["offline"])
        self.assertTrue(info["disponivel"])
        self.assertEqual(info["remota"], "0.2.0")
        self.assertTrue((self.tmp / "data" / "mandos" / "norma-remota.json").is_file())
        indice.write_text(json.dumps({"versao_atual": "0.1.0", "versoes": ["0.1.0"]}), encoding="utf-8")
        info2 = normas.verificar_atualizacao(indice.as_uri())
        self.assertFalse(info2["disponivel"])
        info3 = normas.verificar_atualizacao("file:///caminho/inexistente/index.json")
        self.assertTrue(info3["offline"])
        self.assertIn("erro", info3)

    def test_cli_norma_atualizar_offline_nao_quebra(self):
        os.environ["MANDOS_NORMA_URL"] = "file:///caminho/inexistente/index.json"
        codigo, saida = self.rodar_cli("norma", "--atualizar")
        self.assertEqual(codigo, 0)
        self.assertIn("Modo offline", saida)

    def _gerar_site(self) -> Path:
        script = Path(__file__).resolve().parent.parent / "ferramentas" / "gerar-site.py"
        saida_dir = self.tmp / "site-gerado"
        proc = subprocess.run(
            [sys.executable, str(script), "--saida", str(saida_dir)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return saida_dir

    def test_site_gerado_autocontido(self):
        saida_dir = self._gerar_site()
        index = saida_dir / "index.html"
        self.assertTrue(index.is_file())
        html_index = index.read_text(encoding="utf-8")
        self.assertIn("<style>", html_index)
        self.assertIn('class="alternar-tema"', html_index)
        self.assertIn("prefers-reduced-motion", html_index)
        self.assertEqual(html_index.count('class="diagrama"'), 3)
        for marcador in ("fluxo.svg", "papeis.svg", "verificacao.svg"):
            self.assertTrue((Path(__file__).resolve().parent.parent / "ferramentas" / "site" / marcador).is_file())

        norma_html = saida_dir / "normas" / "0.1.0" / "norma.html"
        self.assertTrue(norma_html.is_file())
        self.assertIn("Norma Mandos 0.1.0", norma_html.read_text(encoding="utf-8"))
        self.assertTrue((saida_dir / "normas" / "0.1.0" / "checklist.html").is_file())
        self.assertEqual(
            (saida_dir / "normas" / "0.1.0" / "regras.json").read_bytes(),
            (normas.NORMAS_DIR / "0.1.0" / "regras.json").read_bytes(),
        )
        self.assertTrue((saida_dir / "normas" / "0.1.0" / "regras_estaticas.json").is_file())
        self.assertTrue((saida_dir / "normas" / "index.html").is_file())
        indice = json.loads((saida_dir / "normas" / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(indice["versao_atual"], normas.versao_atual())
        self.assertEqual(indice["versoes"], normas.versoes_embarcadas())
        self.assertTrue(indice["url_base"].endswith("/normas/"))

    def test_site_publica_documentacao_e_diagramas(self):
        saida_dir = self._gerar_site()
        documentos = (
            "arquitetura",
            "certificado",
            "exemplo-validacao",
            "fluxo-revisao",
            "guia-uso",
            "interface-grafica",
            "limitacoes",
            "norma",
            "origem-e-referencias",
        )
        self.assertTrue((saida_dir / "documentacao" / "index.html").is_file())
        for slug in documentos:
            pagina = saida_dir / "documentacao" / f"{slug}.html"
            self.assertTrue(pagina.is_file(), slug)
            self.assertIn("<article class=\"conteudo\">", pagina.read_text(encoding="utf-8"))

        hub = (saida_dir / "documentacao" / "index.html").read_text(encoding="utf-8")
        self.assertEqual(hub.count('class="doc-cartao"'), len(documentos))

        origem = (saida_dir / "documentacao" / "origem-e-referencias.html").read_text(encoding="utf-8")
        for termo in (
            "Tetyana Komarova",
            "Ivan Pinedo",
            "ifpug.org/2026/12/16/",
            "não recebeu endosso",
            "não implementa os clústeres de métricas",
        ):
            self.assertIn(termo, origem)

        fluxo = (saida_dir / "documentacao" / "fluxo-revisao.html").read_text(encoding="utf-8")
        self.assertIn("<table>", fluxo)
        self.assertIn("<ol>", fluxo)
        self.assertRegex(fluxo, r'<h2 id="[^"]+">')
        self.assertIn('class="sumario-nivel-2"', fluxo)

        exemplo = (saida_dir / "documentacao" / "exemplo-validacao.html").read_text(encoding="utf-8")
        self.assertIn("<blockquote>", exemplo)

        checklist = (saida_dir / "normas" / "0.1.0" / "checklist.html").read_text(encoding="utf-8")
        self.assertIn('class="marcador-tarefa"', checklist)

        index = (saida_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn('class="d-traco"', index)
        self.assertIn('class="d-anel"', index)
        self.assertIn('role="img"', index)

    def test_site_multilingue_e_links_relativos(self):
        saida_dir = self._gerar_site()
        esperados = {
            "index.html": ("pt-BR", "Início"),
            "en/index.html": ("en", "Home"),
            "es/index.html": ("es", "Inicio"),
        }
        for relativo, (idioma, rotulo_inicio) in esperados.items():
            html_pagina = (saida_dir / relativo).read_text(encoding="utf-8")
            self.assertIn(f'<html lang="{idioma}">', html_pagina)
            self.assertIn('class="seletor-idioma"', html_pagina)
            self.assertIn(f'hreflang="{idioma if idioma != "pt-BR" else "pt-BR"}"', html_pagina)
            self.assertIn(f'aria-current="page">{rotulo_inicio}</a>', html_pagina)
            self.assertNotIn("{{", html_pagina)

        en_index = (saida_dir / "en" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="documentacao/index.html"', en_index)
        self.assertIn("Skip to content", en_index)
        self.assertIn("evidence · review · seal", en_index)
        es_index = (saida_dir / "es" / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="documentacao/index.html"', es_index)
        self.assertIn("Saltar al contenido", es_index)

        for codigo in ("en", "es"):
            hub = saida_dir / codigo / "documentacao" / "index.html"
            self.assertTrue(hub.is_file())
            conteudo = hub.read_text(encoding="utf-8")
            self.assertIn('class="aviso-idioma"', conteudo)
            self.assertIn("../../documentacao/certificado.html", conteudo)

        paginas = {}
        for pagina in sorted(saida_dir.rglob("*.html")):
            texto = pagina.read_text(encoding="utf-8")
            self.assertNotIn("{{", texto, pagina)
            inspetor = _InspetorHtml()
            inspetor.feed(texto)
            self.assertEqual(len(inspetor.ids), len(set(inspetor.ids)), f"IDs duplicados em {pagina}")
            for ident in inspetor.labels:
                self.assertIn(ident, inspetor.ids, f"aria-labelledby ausente em {pagina}: {ident}")
            self.assertEqual(inspetor.recursos, [], f"Recurso externo em {pagina}")
            self.assertNotIn("@import", texto)
            self.assertNotIn("url(http", texto)
            self.assertNotIn('<link rel="stylesheet"', texto)
            paginas[pagina.resolve()] = (texto, set(inspetor.ids), inspetor.hrefs)

        for pagina, (texto, ids, hrefs) in paginas.items():
            for href in hrefs:
                if href.startswith(("http://", "https://", "mailto:")):
                    continue
                self.assertFalse(href.startswith("/"), f"Link absoluto quebra o base path: {pagina} -> {href}")
                caminho, _, fragmento = href.partition("#")
                destino = (pagina.parent / caminho).resolve() if caminho else pagina
                self.assertTrue(destino.exists(), f"Link quebrado em {pagina}: {href}")
                if fragmento and destino.suffix == ".html":
                    self.assertTrue(destino in paginas, f"Destino HTML não analisado: {pagina} -> {href}")
                    if fragmento:
                        self.assertIn(fragmento, paginas[destino][1], f"Âncora quebrada: {pagina} -> {href}")

    def test_site_comecar_traducao_e_escopo(self):
        saida_dir = self._gerar_site()
        paginas = {
            "pt": (saida_dir / "index.html").read_text(encoding="utf-8"),
            "en": (saida_dir / "en" / "index.html").read_text(encoding="utf-8"),
            "es": (saida_dir / "es" / "index.html").read_text(encoding="utf-8"),
        }
        publico_esperado = {
            "pt": "Para qualquer projeto, escrito por pessoas, por IA ou pelos dois.",
            "en": "For any project, whether written by people, by AI or both.",
            "es": "Para cualquier proyecto, escrito por personas, por IA o por ambos.",
        }
        notas_esperadas = {
            "pt": "O Mandos não executa testes. A equipe pode executar testes por conta própria; isso é opcional e não afeta a elegibilidade no MVP. O foco é análise estática e decisões humanas.",
            "en": "Mandos does not run tests. The team may run tests on its own; doing so is optional and does not affect eligibility in the MVP. The focus is static analysis and human decisions.",
            "es": "Mandos no ejecuta pruebas. El equipo puede ejecutar pruebas por su cuenta; esto es opcional y no afecta la elegibilidad en el MVP. El enfoque es el análisis estático y las decisiones humanas.",
        }
        changelog_esperado = {
            "pt": "Versão inicial da norma com gates G1–G6.",
            "en": "Initial version of the standard with gates G1–G6.",
            "es": "Versión inicial de la norma con gates G1–G6.",
        }
        origem_links = {
            "pt": 'href="documentacao/origem-e-referencias.html"',
            "en": 'href="../documentacao/origem-e-referencias.html"',
            "es": 'href="../documentacao/origem-e-referencias.html"',
        }
        for codigo, html_pagina in paginas.items():
            self.assertIn("Tetyana Komarova", html_pagina, codigo)
            self.assertIn("Ivan Pinedo", html_pagina, codigo)
            self.assertIn(origem_links[codigo], html_pagina, codigo)
            self.assertIn("Inspiração e referências" if codigo == "pt" else (
                "Inspiration and references" if codigo == "en" else "Inspiración y referencias"
            ), html_pagina, codigo)
            for ident in (
                "problema",
                "como-funciona",
                "aplicabilidade",
                "certificado",
                "comecar",
                "uso",
                "norma",
            ):
                self.assertIn(f'id="{ident}"', html_pagina, f"{codigo}:{ident}")
            self.assertIn('class="hero-publico"', html_pagina, codigo)
            self.assertIn('class="hero-aviso"', html_pagina, codigo)
            self.assertIn('href="https://github.com/BrunoGiubilei/mandos"', html_pagina, codigo)
            self.assertIn("./scripts/instalar-gui.sh", html_pagina, codigo)
            self.assertIn('class="nota-argumentos"', html_pagina, codigo)
            self.assertIn("--repo", html_pagina, codigo)
            self.assertIn(publico_esperado[codigo], html_pagina, codigo)
            self.assertIn(notas_esperadas[codigo], html_pagina, codigo)
            self.assertIn(changelog_esperado[codigo], html_pagina, codigo)
            self.assertNotIn("Execução de testes em produção é opcional", html_pagina, codigo)
            self.assertNotIn("Initial MVP. Running tests in production", html_pagina, codigo)
            self.assertNotIn("MVP inicial. La ejecución de pruebas en producción", html_pagina, codigo)
            self.assertNotIn("&lt;certificado.json&gt;", html_pagina, codigo)
            self.assertIn("python3 -m mandos chave gerar", html_pagina, codigo)
            self.assertIn("mandos emitir --run-id", html_pagina, codigo)

        self.assertIn(
            "python3 -m mandos snapshot --repo /caminho/do/projeto --run-id revisao-2026",
            paginas["pt"],
        )
        self.assertIn("python3 -m mandos analisar --repo revisao-2026", paginas["pt"])
        self.assertIn("python3 -m mandos revisar revisao-2026", paginas["pt"])
        self.assertIn("python3 -m mandos verificar revisao-2026", paginas["pt"])
        self.assertIn("python3 -m mandos snapshot --repo /path/to/project --run-id review-2026", paginas["en"])
        self.assertIn("python3 -m mandos verificar review-2026", paginas["en"])
        self.assertIn("python3 -m mandos snapshot --repo /ruta/al/proyecto --run-id revision-2026", paginas["es"])
        self.assertIn("python3 -m mandos verificar revision-2026", paginas["es"])

        en = paginas["en"]
        self.assertIn("View on GitHub", en)
        self.assertIn("Read standard 0.1.0 (in Portuguese)", en)
        self.assertIn("Standards (in Portuguese)", en)
        self.assertIn("Read full limitations and scope (in Portuguese)", en)
        self.assertIn("View checklist (in Portuguese)", en)
        self.assertIn("Validation example (in Portuguese)", en)
        self.assertIn("If any of gates G1–G5 is pending", en)
        self.assertNotIn("Mandos Norm", en)
        self.assertNotIn("construction prompts", en)
        self.assertNotIn("consult norms", en)
        self.assertNotIn("Versão inicial da norma", en)

        es = paginas["es"]
        self.assertIn("Ver en GitHub", es)
        self.assertIn("gate (control obligatorio)", es)
        self.assertIn("huella digital (fingerprint)", es)
        self.assertIn("Normas (en portugués)", es)
        self.assertIn("Leer las limitaciones y el alcance completos (en portugués)", es)
        self.assertIn("Ver checklist (en portugués)", es)
        self.assertIn("Ejemplo de validación (en portugués)", es)
        self.assertIn("Si cualquiera de los gates G1–G5 está pendiente", es)
        self.assertIn("Versión inicial de la norma con gates G1–G6.", es)
        self.assertNotIn("Versão inicial da norma", es)

        for codigo in ("en", "es"):
            hub = (saida_dir / codigo / "documentacao" / "index.html").read_text(encoding="utf-8")
            self.assertEqual(hub.count('class="doc-idioma"'), 9)
            self.assertIn("(in Portuguese)" if codigo == "en" else "(en portugués)", hub)

    def test_nova_versao_embarcada_preserva_anterior_e_reemissao(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-v2")
        self.analisar("run-v2")
        self.preparar_revisao_completa("run-v2")
        self.gerar_chave()
        self.assertEqual(self.emitir("run-v2")[0], 0)
        pasta_run = armazenamento.run_dir("run-v2")
        cert_antigo = self.tmp / "cert-0.1.0.json"
        cert_antigo.write_bytes((pasta_run / "certificado-mandos.json").read_bytes())

        raiz_original = normas.NORMAS_DIR
        tmp_normas = self.tmp / "normas"
        shutil.copytree(raiz_original / "0.1.0", tmp_normas / "0.1.0")
        shutil.copytree(raiz_original / "0.1.0", tmp_normas / "0.2.0")
        regras_path = tmp_normas / "0.2.0" / "regras.json"
        regras = json.loads(regras_path.read_text(encoding="utf-8"))
        regras["versao"] = "0.2.0"
        regras["data_publicacao"] = "2026-12-26"
        regras["versoes_anteriores"] = ["0.1.0"]
        regras["changelog"].append(
            {"versao": "0.2.0", "data": "2026-12-26", "notas": "Fixture de teste de nova versão."}
        )
        regras_path.write_text(json.dumps(regras, ensure_ascii=False, indent=2), encoding="utf-8")
        original_antes = (raiz_original / "0.1.0" / "regras.json").read_bytes()

        with mock.patch.object(normas, "NORMAS_DIR", tmp_normas):
            self.assertEqual(normas.versoes_embarcadas(), ["0.1.0", "0.2.0"])
            self.assertEqual(normas.versao_atual(), "0.2.0")
            codigo, saida = self.rodar_cli("norma", "--reemitir", "run-v2", "--norma", "0.2.0")
            self.assertEqual(codigo, 0, saida)
            atualizada = armazenamento.carregar_run("run-v2")
            self.assertEqual(len(atualizada["emissoes_anteriores"]), 1)
            caminho_novo = pasta_run / "certificado-mandos-0.2.0.json"
            self.assertTrue(caminho_novo.is_file())
            cert_novo = json.loads(caminho_novo.read_text(encoding="utf-8"))
            self.assertEqual(cert_novo["norma_versao"], "0.2.0")
            self.assertEqual(cert_novo["esquema"], "mandos-certificado-0.1.0")
            codigo, saida = self.rodar_cli("verificar", "run-v2", "--caminho", str(cert_antigo))
            self.assertEqual(codigo, 0, saida)
            codigo, saida = self.rodar_cli("verificar", "run-v2", "--caminho", str(caminho_novo))
            self.assertEqual(codigo, 0, saida)
        self.assertEqual((raiz_original / "0.1.0" / "regras.json").read_bytes(), original_antes)

    def test_norma_mantem_certificado_antigo_apos_reemissao(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-hist")
        self.analisar("run-hist")
        self.preparar_revisao_completa("run-hist")
        self.gerar_chave()
        self.assertEqual(self.emitir("run-hist")[0], 0)
        json_antigo = self.tmp / "antigo.json"
        caminho_padrao = self.tmp / "data" / "mandos" / "runs" / "run-hist" / "certificado-mandos.json"
        json_antigo.write_text(caminho_padrao.read_text(encoding="utf-8"), encoding="utf-8")
        codigo, saida = self.rodar_cli("norma", "--reemitir", "run-hist")
        self.assertEqual(codigo, 0, saida)
        run = armazenamento.carregar_run("run-hist")
        self.assertEqual(len(run["emissoes_anteriores"]), 1)
        self.assertTrue((caminho_padrao.parent / "certificado-mandos-0.1.0.json").is_file())
        # certificado antigo continua verificável
        codigo, saida = self.rodar_cli("verificar", "run-hist", "--caminho", str(json_antigo))
        self.assertEqual(codigo, 0, saida)


if __name__ == "__main__":
    unittest.main()
