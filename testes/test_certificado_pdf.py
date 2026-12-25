# SPDX-License-Identifier: MIT
import json
import unittest
from pathlib import Path

from apoio import CasoMandos, repo_com_achado, repo_com_varios_padroes
from mandos import armazenamento, normas


class TestCertificadoPdf(CasoMandos):
    def _fluxo(self, arquivos=None, run_id="run-pdf"):
        repo = self.criar_repo(arquivos or repo_com_achado())
        self.snapshot(repo, run_id)
        self.analisar(run_id)
        self.preparar_revisao_completa(run_id)
        self.gerar_chave()
        return run_id

    def test_emitir_json_e_pdf_consistentes(self):
        run_id = self._fluxo(repo_com_varios_padroes())
        json_path = self.tmp / "cert.json"
        pdf_path = self.tmp / "cert.pdf"
        codigo, saida = self.emitir(
            run_id,
            extra=["--output", str(json_path), "--pdf", str(pdf_path)],
        )
        self.assertEqual(codigo, 0, saida)
        self.assertTrue(json_path.is_file())
        self.assertTrue(pdf_path.is_file())
        dados = json.loads(json_path.read_text(encoding="utf-8"))
        self.assertEqual(dados["esquema"], "mandos-certificado-0.1.0")
        self.assertEqual(dados["assinatura_tipo"], "ed25519-local")
        self.assertEqual(dados["run_id"], run_id)
        self.assertEqual(dados["assinatura_tipo"], "ed25519-local")
        self.assertTrue(dados["chave_publica"].startswith("-----BEGIN PUBLIC KEY-----"))
        self.assertEqual(len(dados["tree_hash"]), 64)
        self.assertTrue(dados["commit"])
        for gid in ("G1", "G2", "G3", "G4", "G5", "G6"):
            self.assertTrue(dados["gates"][gid]["atendido"], gid)
        self.assertTrue(dados["achados"])
        self.assertTrue(dados["decisoes"])
        self.assertIn("autodeclaração", dados["limitacoes"].lower())

        pdf_bytes = pdf_path.read_bytes()
        self.assertGreater(len(pdf_bytes), 500)
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", pdf_bytes[-100:])
        for esperado in ("Certificado Mandos", "Gates da norma", run_id, "Tree Hash", "ed25519-local"):
            self.assertIn(esperado.encode("cp1252"), pdf_bytes)

        run = armazenamento.carregar_run(run_id)
        self.assertEqual(run["emissao"]["caminho_json"], str(json_path))
        self.assertEqual(run["emissao"]["caminho_pdf"], str(pdf_path))
        self.assertEqual(run["historico"][-1]["tipo"], "emissao")
        gates = normas.avaliar_gates(run)
        self.assertTrue(gates["G6"]["atendido"])

    def test_pdf_sem_caminho_gera_ao_lado_do_json(self):
        run_id = self._fluxo(run_id="run-pdf2")
        json_path = self.tmp / "saida.json"
        codigo, saida = self.emitir(run_id, extra=["--output", str(json_path), "--pdf"])
        self.assertEqual(codigo, 0, saida)
        self.assertTrue((self.tmp / "saida.pdf").is_file())

    def test_pdf_multipaginas_com_muitos_achados(self):
        linhas = ["import subprocess"]
        for i in range(60):
            linhas.append(f"subprocess.run('echo {i}', shell=True)")
        repo = self.criar_repo(
            {
                "README.md": "# Muitos\n",
                "docs/requisitos.md": "- REQ-001\n",
                "src/muitos.py": "\n".join(linhas) + "\n",
            }
        )
        self.snapshot(repo, "run-muitos")
        self.analisar("run-muitos")
        # aprova todos com decisões
        run = armazenamento.carregar_run("run-muitos")
        decisoes = [
            {"achado_id": a["id"], "decisao": "confirmado", "justificativa": "ok"}
            for a in run["analise"]["achados"]
        ]
        arquivo = self.tmp / "dec.json"
        arquivo.write_text(
            json.dumps(
                {
                    "revisor": "Ana",
                    "decisoes": decisoes,
                    "confirmar_registros": True,
                    "justificativa_registros": "ok",
                    "confirmar_rastreabilidade": True,
                    "justificativa_rastreabilidade": "ok",
                    "confirmar_achados": True,
                    "justificativa_achados": "ok",
                }
            ),
            encoding="utf-8",
        )
        self.assertEqual(self.rodar_cli("revisar", "run-muitos", "--decisoes", str(arquivo))[0], 0)
        self.gerar_chave()
        pdf = self.tmp / "muitos.pdf"
        codigo, saida = self.emitir("run-muitos", extra=["--output", str(self.tmp / "m.json"), "--pdf", str(pdf)])
        self.assertEqual(codigo, 0, saida)
        dados = pdf.read_bytes()
        self.assertGreater(dados.count(b"/Type /Page "), 1)
        self.assertIn(b"pagina 1 de", dados.replace(b"p\xe1gina", b"pagina"))


if __name__ == "__main__":
    unittest.main()
