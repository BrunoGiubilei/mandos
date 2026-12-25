# SPDX-License-Identifier: MIT
import json
import unittest
from pathlib import Path

from apoio import CasoMandos
from mandos import armazenamento
from mandos.analise import analisar_run
from mandos.snapshot import _tree_hash, snapshot


class TestSnapshot(CasoMandos):
    def test_snapshot_local_git_campos_e_hash_deterministico(self):
        repo = self.criar_repo({"README.md": "# A\n", "src/a.py": "print('oi')\n"})
        run1 = self.snapshot(repo, "run-a")
        run2 = self.snapshot(repo, "run-b")
        snap1 = run1["snapshot"]
        snap2 = run2["snapshot"]
        self.assertRegex(snap1["tree_hash"], r"^[0-9a-f]{64}$")
        self.assertEqual(snap1["tree_hash"], snap2["tree_hash"])
        self.assertRegex(snap1["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(snap1["repo_url"], f"file://{repo.resolve()}")
        self.assertEqual(snap1["repo_local_path"], str(repo.resolve()))
        self.assertEqual(snap1["ref"], "HEAD")
        self.assertNotEqual(Path(snap1["snapshot_dir"]), repo)
        self.assertTrue((Path(snap1["snapshot_dir"]) / "README.md").is_file())
        self.assertFalse((Path(snap1["snapshot_dir"]) / ".git").exists())
        self.assertEqual(run1["historico"][-1]["tipo"], "snapshot")
        self.assertEqual(armazenamento.carregar_run("run-a")["run_id"], "run-a")

    def test_snapshot_ref_tag_e_tree_hash_muda_com_conteudo(self):
        repo = self.criar_repo({"arquivo.txt": "v1\n"})
        self._git(repo, "tag", "v1")
        (repo / "arquivo.txt").write_text("v2\n", encoding="utf-8")
        self._git(repo, "commit", "-qam", "v2")
        self._git(repo, "tag", "v2")
        r_v1 = snapshot(repo, ref="v1", run_id="run-v1")
        r_v2 = snapshot(repo, ref="v2", run_id="run-v2")
        self.assertNotEqual(r_v1["snapshot"]["tree_hash"], r_v2["snapshot"]["tree_hash"])
        self.assertEqual((Path(r_v1["snapshot"]["snapshot_dir"]) / "arquivo.txt").read_text(), "v1\n")

    def test_snapshot_diretorio_comum_sem_git(self):
        repo = self.criar_repo({"a.txt": "conteudo\n"}, git=False)
        run = snapshot(repo, run_id="run-dir")
        self.assertEqual(run["snapshot"]["commit"], "")
        self.assertRegex(run["snapshot"]["tree_hash"], r"^[0-9a-f]{64}$")
        self.assertTrue((Path(run["snapshot"]["snapshot_dir"]) / "a.txt").is_file())

    def test_snapshot_output_dir_customizado_e_ref_invalida(self):
        repo = self.criar_repo({"a.txt": "x\n"})
        destino = self.tmp / "saida-custom"
        run = snapshot(repo, output_dir=destino, run_id="run-custom")
        self.assertTrue((destino / "run.json").is_file())
        self.assertEqual(armazenamento.carregar_run(str(destino))["run_id"], "run-custom")
        self.assertEqual(run["run_id"], "run-custom")
        with self.assertRaises(ValueError):
            snapshot(repo, ref="nao-existe", run_id="run-erro")

    def test_snapshot_nao_sobrescreve_run_existente(self):
        repo = self.criar_repo({"a.txt": "x\n"})
        self.snapshot(repo, "run-dup")
        with self.assertRaises(FileExistsError):
            snapshot(repo, run_id="run-dup")

    def test_analisar_preserva_snapshot_e_historico(self):
        repo = self.criar_repo({"README.md": "# A\n", "src/a.py": "print('ok')\n"})
        run = self.snapshot(repo, "run-meta")
        h_antes = len(run["historico"])
        tree = run["snapshot"]["tree_hash"]
        atualizada = analisar_run("run-meta")
        self.assertEqual(atualizada["snapshot"]["tree_hash"], tree)
        self.assertEqual(atualizada["snapshot"]["repo_url"], run["snapshot"]["repo_url"])
        self.assertEqual(atualizada["snapshot"]["commit"], run["snapshot"]["commit"])
        self.assertTrue(atualizada["analise"]["executada_em"])
        self.assertEqual(len(atualizada["historico"]), h_antes + 1)
        self.assertEqual(atualizada["historico"][-1]["tipo"], "analise")
        self.assertEqual(atualizada["snapshot"]["tree_hash"], tree)
        atualizada2 = analisar_run("run-meta")
        self.assertEqual(atualizada2["snapshot"]["tree_hash"], tree)
        self.assertEqual(len(atualizada2["historico"]), h_antes + 2)

    def test_inventario_manifests_e_linguagens(self):
        repo = self.criar_repo(
            {
                "pyproject.toml": '[project]\nname="x"\ndependencies=["requests>=2"]\n',
                "requirements-dev.txt": "pytest==8\n",
                "package.json": json.dumps({"dependencies": {"left-pad": "1.0.0"}}),
                "go.mod": "module x\nrequire (\n github.com/y/z v1.0.0\n)\n",
                "script": "#!/usr/bin/env python3\nprint(1)\n",
                "src/m.py": "x=1\n",
                "tests/test_m.py": "def test_x(): pass\n",
            }
        )
        run = self.snapshot(repo, "run-inv")
        inv = run["analise"]["inventario"]
        for chave in ("linguagens", "arquivos", "modulos", "dependencias", "total_arquivos"):
            self.assertIn(chave, inv)
        self.assertIn("python", inv["linguagens"])
        tipos = {d["tipo"] for d in inv["dependencias"]}
        self.assertTrue({"pip", "npm", "go"}.issubset(tipos))
        self.assertIn("tests/test_m.py", inv["testes"])
        self.assertIn("src", inv["modulos"]["diretorios"])

    def test_tree_hash_inclui_symlink_sem_seguir(self):
        repo = self.criar_repo({"a.txt": "a\n"}, git=False)
        fora = self.tmp / "fora.txt"
        fora.write_text("segredo\n", encoding="utf-8")
        (repo / "link").symlink_to("a.txt")
        h1 = _tree_hash(repo)
        (repo / "link").unlink()
        h2 = _tree_hash(repo)
        self.assertNotEqual(h1, h2)

    def test_snapshot_inventario_only_local_nao_copia(self):
        repo = self.criar_repo({"README.md": "# A\n"})
        run = snapshot(repo, run_id="run-inv-only", inventario_only=True)
        self.assertTrue(run["snapshot"]["inventario_only"])
        self.assertEqual(run["snapshot"]["snapshot_dir"], str(repo.resolve()))
        self.assertFalse((armazenamento.run_dir("run-inv-only") / "repo").exists())


if __name__ == "__main__":
    unittest.main()
