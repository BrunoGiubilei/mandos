# SPDX-License-Identifier: MIT
import json
import unittest
from pathlib import Path

from apoio import CasoMandos, repo_com_achado
from mandos import armazenamento


class TestCliE2E(CasoMandos):
    def test_help_version_e_comandos(self):
        codigo, saida = self.rodar_cli("--help")
        self.assertEqual(codigo, 0)
        self.assertIn("snapshot", saida)
        self.assertIn("revisar", saida)
        codigo, saida = self.rodar_cli("--version")
        self.assertEqual(codigo, 0)
        self.assertIn("Mandos 0.1.0", saida)
        codigo, saida = self.rodar_cli("comando-inexistente")
        self.assertNotEqual(codigo, 0)

    def test_fluxo_completo_snapshot_analisar_revisar_emitir_verificar(self):
        repo = self.criar_repo(repo_com_achado())
        run = self.snapshot(repo, "run-e2e")
        self.assertIsNone(run.get("id"))
        self.assertEqual(run["run_id"], "run-e2e")

        run = self.analisar("run-e2e")
        self.assertTrue(run["analise"]["achados"])

        chave = self.gerar_chave()
        arquivo = self.preparar_revisao_completa("run-e2e")
        json_path = self.tmp / "cert-e2e.json"
        pdf_path = self.tmp / "cert-e2e.pdf"

        # automação sem TTY e sem prompts
        codigo, saida = self.emitir(
            "run-e2e",
            extra=["--output", str(json_path), "--pdf", str(pdf_path)],
        )
        self.assertEqual(codigo, 0, saida)
        self.assertIn(chave["fingerprint"], saida)
        self.assertTrue(json_path.is_file())
        self.assertTrue(pdf_path.is_file())

        codigo, saida = self.rodar_cli("verificar", "run-e2e", "--caminho", str(json_path))
        self.assertEqual(codigo, 0, saida)
        self.assertIn("Certificado válido", saida)

        # verificação usando chave pública explícita
        codigo, saida = self.rodar_cli(
            "verificar", "run-e2e", "--caminho", str(json_path), "--chave", chave["publica"]
        )
        self.assertEqual(codigo, 0, saida)

        # adulteração deve falhar
        dados = json.loads(json_path.read_text(encoding="utf-8"))
        dados["emissor"] = "Fraudador"
        adulterado = self.tmp / "adulterado.json"
        adulterado.write_text(json.dumps(dados), encoding="utf-8")
        codigo, saida = self.rodar_cli("verificar", "run-e2e", "--caminho", str(adulterado))
        self.assertEqual(codigo, 1)
        self.assertIn("assinatura_invalida", saida)

        # verificar só pelo caminho (sem run_id) funciona
        codigo, saida = self.rodar_cli("verificar", "--caminho", str(json_path))
        self.assertEqual(codigo, 0, saida)

        # run atualizada com emissão e histórico
        atual = armazenamento.carregar_run("run-e2e")
        self.assertEqual(atual["emissao"]["emissor"], "Equipe Teste")
        self.assertEqual(atual["emissao"]["fingerprint"], chave["fingerprint"])
        tipos = [h["tipo"] for h in atual["historico"]]
        self.assertEqual(tipos, ["snapshot", "analise", "revisao", "emissao"])

    def test_emitir_sem_run_id_usa_a_mais_recente(self):
        for i, run_id in enumerate(("run-antiga", "run-nova"), 1):
            repo = self.criar_repo(repo_com_achado(), nome=f"repo{i}")
            self.snapshot(repo, run_id)
            self.analisar(run_id)
            self.preparar_revisao_completa(run_id)
        self.gerar_chave()
        # força datas distintas para garantir ordenação determinística
        for run_id, data in (("run-antiga", "2026-01-01T00:00:00Z"), ("run-nova", "2026-12-31T00:00:00Z")):
            caminho = armazenamento.caminho_run(run_id)
            run = armazenamento.carregar_run(run_id)
            run["criado_em"] = data
            caminho.write_text(json.dumps(run), encoding="utf-8")
        codigo, saida = self.rodar_cli("emitir", "--emissor", "Equipe")
        self.assertEqual(codigo, 0, saida)
        self.assertIn("run-nova", saida)
        cert = json.loads((armazenamento.run_dir("run-nova") / "certificado-mandos.json").read_text())
        self.assertEqual(cert["run_id"], "run-nova")

    def test_revisar_status_sem_run_e_emitir_sem_runs(self):
        codigo, saida = self.rodar_cli("revisar", "--status")
        self.assertEqual(codigo, 1)
        self.assertIn("Nenhuma execução", saida)
        codigo, saida = self.rodar_cli("emitir")
        self.assertEqual(codigo, 1)
        self.assertIn("Nenhuma execução", saida)

    def test_analisar_interativo_abre_revisao(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-i")
        # com --interativo, o revisor é perguntado primeiro
        entradas = "\n".join(
            [
                "Bia Revisora",
                "confirmado",
                "Ok.",
                "",
                "s",
                "Registros.",
                "s",
                "Matriz.",
                "s",
                "Achados.",
            ]
        )
        codigo, saida = self.rodar_cli("analisar", "--repo", "run-i", "--interativo", entrada=entradas)
        self.assertEqual(codigo, 0, saida)
        run = armazenamento.carregar_run("run-i")
        self.assertTrue(run["revisao"]["concluida_em"])

    def test_chave_gerar_listar_e_snapshot_output(self):
        codigo, saida = self.rodar_cli("chave", "gerar")
        self.assertEqual(codigo, 0, saida)
        self.assertIn("Fingerprint:", saida)
        codigo, saida = self.rodar_cli("chave", "listar")
        self.assertEqual(codigo, 0, saida)
        self.assertIn("privada.pem", saida)
        codigo, saida = self.rodar_cli("chave", "gerar")
        self.assertEqual(codigo, 1)
        self.assertIn("Já existe chave", saida)

        repo = self.criar_repo()
        destino = self.tmp / "run-custom-e2e"
        codigo, saida = self.rodar_cli(
            "snapshot", "--repo", str(repo), "--output", str(destino), "--run-id", "run-c"
        )
        self.assertEqual(codigo, 0, saida)
        self.assertTrue((destino / "run.json").is_file())
        codigo, saida = self.rodar_cli("analisar", "--repo", str(destino))
        self.assertEqual(codigo, 0, saida)
        self.assertEqual(armazenamento.carregar_run(str(destino))["run_id"], "run-c")


if __name__ == "__main__":
    unittest.main()
