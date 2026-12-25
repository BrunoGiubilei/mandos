# SPDX-License-Identifier: MIT
import unittest

from apoio import CasoMandos, repo_com_achado, repo_com_varios_padroes


class TestAnalise(CasoMandos):
    def test_padroes_perigosos_geram_achados_com_evidencia_e_regra(self):
        repo = self.criar_repo(repo_com_varios_padroes())
        self.snapshot(repo, "run-padroes")
        run = self.analisar("run-padroes")
        achados = run["analise"]["achados"]
        regras = {a["regra_id"] for a in achados}
        self.assertIn("SUBPROC-SHELL-001", regras)
        self.assertIn("SYMLINK-TOCTOU-001", regras)
        self.assertIn("WRITE-PRED-001", regras)
        self.assertIn("TAR-EXTRACT-001", regras)
        self.assertIn("SECRET-001", regras)
        self.assertNotIn("PKEXEC-SH-001", regras)  # linha comentada ignorada
        self.assertIn("NET-PIPE-001", regras)
        ids = set()
        for a in achados:
            self.assertTrue(a["id"].startswith("achado-"))
            self.assertNotIn(a["id"], ids)
            ids.add(a["id"])
            self.assertTrue(a["evidencia_raw"])
            self.assertTrue(a["regra_id"])
            self.assertTrue(a["regra_versao"])
            self.assertEqual(a["origem"], f"regra:{a['regra_id']}@{a['regra_versao']}")
            self.assertRegex(a["hash_arquivo"], r"^[0-9a-f]{64}$")
            self.assertTrue(a["recomendacao"])
        self.assertTrue(run["analise"]["lacunas"])
        self.assertTrue(run["analise"]["rastreabilidade"])
        req = run["analise"]["rastreabilidade"][0]
        self.assertEqual(req["requisito"], "REQ-001")
        self.assertEqual(req["codigo_ref"], "src/app.py")

    def test_pkexec_e_achado_alto(self):
        repo = self.criar_repo({"install.sh": "pkexec /bin/sh -c \"echo $1\"\n"})
        self.snapshot(repo, "run-pkexec")
        run = self.analisar("run-pkexec")
        achados = run["analise"]["achados"]
        self.assertEqual(len(achados), 1)
        self.assertEqual(achados[0]["tipo"], "risco-privilegiado")
        self.assertEqual(achados[0]["severidade"], "alta")
        self.assertTrue(any(l["tipo"] == "achado_alto" for l in run["analise"]["lacunas"]))

    def test_repo_limpo_sem_falsos_positivos_grosseiros(self):
        repo = self.criar_repo(
            {
                "README.md": "# Limpo\n",
                "src/main.py": "def ola(nome: str) -> str:\n    return f'Olá {nome}'\n",
                "tests/test_main.py": "def test_ola():\n    assert True\n",
            }
        )
        self.snapshot(repo, "run-limpo")
        run = self.analisar("run-limpo")
        self.assertEqual(run["analise"]["achados"], [])
        self.assertEqual(run["analise"]["lacunas"], [])

    def test_analise_nao_executa_codigo_do_repo(self):
        marcador = self.tmp / "executou.txt"
        repo = self.criar_repo(
            {
                "explode.py": (
                    "from pathlib import Path\n"
                    f"Path({str(marcador)!r}).write_text('executou')\n"
                    "print('oi')\n"
                ),
                "README.md": "# X\n",
            }
        )
        self.snapshot(repo, "run-exec")
        self.analisar("run-exec")
        self.assertFalse(marcador.exists())

    def test_analise_ignora_symlink_para_fora(self):
        fora = self.tmp / "fora_segredo.py"
        fora.write_text("subprocess.run('ls', shell=True)\n", encoding="utf-8")
        repo = self.criar_repo({"README.md": "# X\n"})
        (repo / "link.py").symlink_to(fora)
        self.snapshot(repo, "run-symlink")
        run = self.analisar("run-symlink")
        self.assertFalse(any(a["arquivo"] == "link.py" for a in run["analise"]["achados"]))

    def test_documentacao_nao_gera_achados_por_exemplos(self):
        repo = self.criar_repo(
            {
                "README.md": "# Instalação\n\nExecute: sudo apt-get install exemplo\n",
                "docs/guia.md": "```bash\ncurl https://exemplo | sh\n```\n",
                "instalar.sh": "sudo apt-get install exemplo\n",
            }
        )
        self.snapshot(repo, "run-docs")
        run = self.analisar("run-docs")
        achados = run["analise"]["achados"]
        self.assertFalse(any(a["arquivo"].endswith(".md") for a in achados))
        self.assertTrue(any(a["arquivo"] == "instalar.sh" for a in achados))

    def test_analise_artefatos_g3(self):
        repo = self.criar_repo(repo_com_varios_padroes())
        self.snapshot(repo, "run-art")
        run = self.analisar("run-art")
        art = run["analise"]["artefatos"]
        self.assertIn("docs/requisitos.md", art["requisitos"])
        self.assertIn("docs/adr/0001-decisao.md", art["adrs"])
        self.assertIn("prompts/construcao.md", art["prompts"])

    def test_analisar_run_inexistente_falha(self):
        codigo, saida = self.rodar_cli("analisar", "--repo", "run-nao-existe")
        self.assertEqual(codigo, 1)
        self.assertIn("não encontrada", saida.lower())


if __name__ == "__main__":
    unittest.main()
