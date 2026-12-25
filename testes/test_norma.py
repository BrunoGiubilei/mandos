# SPDX-License-Identifier: MIT
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

from apoio import CasoMandos
from mandos import armazenamento, normas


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

    def test_site_gerado_autocontido(self):
        script = Path(__file__).resolve().parent.parent / "ferramentas" / "gerar-site.py"
        saida_dir = self.tmp / "site-gerado"
        proc = subprocess.run(
            [sys.executable, str(script), "--saida", str(saida_dir)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        index = saida_dir / "index.html"
        self.assertTrue(index.is_file())
        self.assertIn("<style>", index.read_text(encoding="utf-8"))
        norma_html = saida_dir / "normas" / "0.1.0" / "norma.html"
        self.assertTrue(norma_html.is_file())
        self.assertIn("Norma Mandos 0.1.0", norma_html.read_text(encoding="utf-8"))
        self.assertTrue((saida_dir / "normas" / "0.1.0" / "checklist.html").is_file())
        self.assertTrue((saida_dir / "normas" / "0.1.0" / "regras.json").is_file())
        indice_url = saida_dir / "normas" / "index.html"
        self.assertTrue(indice_url.is_file())

    def test_norma_mantem_certificado_antigo_apos_reemissao(self):
        from apoio import repo_com_achado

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
