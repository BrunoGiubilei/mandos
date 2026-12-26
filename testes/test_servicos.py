# SPDX-License-Identifier: MIT
"""Testes dos serviços de alto nível compartilhados entre CLI e GUI."""

from __future__ import annotations

import unittest
from pathlib import Path

from apoio import CasoMandos, repo_com_achado
from mandos import armazenamento, core, servicos


class TestServicos(CasoMandos):
    def _preparar_run(self, run_id: str) -> None:
        repo = self.criar_repo(repo_com_achado(), nome=f"repo-{run_id}")
        self.snapshot(repo, run_id)
        self.analisar(run_id)
        self.preparar_revisao_completa(run_id)

    def test_resolver_pdf_path(self):
        run_id = "run-pdf"
        self._preparar_run(run_id)
        pasta_run = armazenamento.caminho_run(run_id).parent
        saida = self.tmp / "certificado.json"

        self.assertIsNone(servicos.resolver_pdf_path(run_id, None, None))
        self.assertEqual(
            servicos.resolver_pdf_path(run_id, str(saida), ""),
            str(saida.with_suffix(".pdf")),
        )
        self.assertEqual(
            servicos.resolver_pdf_path(run_id, None, ""),
            str(pasta_run / "certificado-mandos.pdf"),
        )
        self.assertEqual(
            servicos.resolver_pdf_path(run_id, str(saida), str(self.tmp / "explicito.pdf")),
            str(self.tmp / "explicito.pdf"),
        )
        self.assertEqual(
            servicos.resolver_pdf_path(run_id, str(saida), None),
            None,
        )

    def test_emitir_run_com_saida_customizada_e_pdf(self):
        run_id = "run-serv"
        self._preparar_run(run_id)
        self.gerar_chave()
        saida = self.tmp / "saida" / "certificado.json"
        saida.parent.mkdir(parents=True, exist_ok=True)

        cert, destino, pdf_final = servicos.emitir_run(
            run_id,
            emissor="Equipe GUI",
            output=str(saida),
            pdf="",
        )
        self.assertEqual(cert.run_id, run_id)
        self.assertEqual(cert.emissor, "Equipe GUI")
        self.assertEqual(Path(destino), saida)
        self.assertEqual(Path(pdf_final), saida.with_suffix(".pdf"))
        self.assertTrue(saida.is_file())
        self.assertTrue(pdf_final.is_file())

        run = armazenamento.carregar_run(run_id)
        self.assertEqual(run["emissao"]["emissor"], "Equipe GUI")
        self.assertEqual(run["emissao"]["caminho_json"], str(saida))
        self.assertEqual(
            servicos.caminho_certificado_da_run(run_id),
            saida,
        )

    def test_caminho_certificado_da_run_fallbacks(self):
        run_id = "run-fallback"
        self._preparar_run(run_id)
        self.gerar_chave()
        saida = self.tmp / "custom.json"
        _cert, destino, _pdf = servicos.emitir_run(run_id, output=str(saida), pdf=None)
        self.assertEqual(Path(destino), saida)
        self.assertEqual(servicos.caminho_certificado_da_run(run_id), saida)

        # sem o arquivo registrado, usa o certificado padrão da run se existir
        saida.unlink()
        pasta_run = armazenamento.caminho_run(run_id).parent
        base = pasta_run / "certificado-mandos.json"
        base.write_text("{}", encoding="utf-8")
        self.assertEqual(servicos.caminho_certificado_da_run(run_id), base)

        # sem o padrão, tenta o certificado dentro do snapshot
        base.unlink()
        run = armazenamento.carregar_run(run_id)
        snapshot_dir = Path(run["snapshot"]["snapshot_dir"])
        alternativo = snapshot_dir / "certificado-mandos.json"
        alternativo.write_text("{}", encoding="utf-8")
        self.assertEqual(servicos.caminho_certificado_da_run(run_id), alternativo)

        # sem nenhum arquivo, retorna o caminho padrão esperado
        alternativo.unlink()
        self.assertEqual(servicos.caminho_certificado_da_run(run_id), base)

    def test_reemitir_run_preserva_emissao_e_arquivo_anterior(self):
        run_id = "run-reem"
        self._preparar_run(run_id)
        self.gerar_chave()
        antigo = self.tmp / "certificado-antigo.json"
        servicos.emitir_run(run_id, emissor="Equipe", output=str(antigo), pdf=None)
        self.assertTrue(antigo.is_file())

        cert, destino, pdf_final = servicos.reemitir_run(run_id, norma="0.1.0")
        self.assertEqual(cert.run_id, run_id)
        self.assertEqual(cert.norma_versao, "0.1.0")
        esperado = armazenamento.caminho_run(run_id).parent / "certificado-mandos-0.1.0.json"
        self.assertEqual(Path(destino), esperado)
        self.assertIsNone(pdf_final)
        self.assertTrue(esperado.is_file())
        # o arquivo antigo não é apagado
        self.assertTrue(antigo.is_file())

        run = armazenamento.carregar_run(run_id)
        self.assertEqual(run["emissao"]["caminho_json"], str(esperado))
        self.assertEqual(len(run["emissoes_anteriores"]), 1)
        self.assertEqual(run["emissoes_anteriores"][0]["caminho_json"], str(antigo))

        # o novo certificado verifica normalmente
        resultado = core.verificar_certificado_json(esperado)
        self.assertTrue(resultado["ok"], resultado)


if __name__ == "__main__":
    unittest.main()
