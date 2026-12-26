# SPDX-License-Identifier: MIT
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "scripts" / "instalar-gui.sh"


class TestInstaladorGui(unittest.TestCase):
    def test_sintaxe_e_ajuda(self):
        self.assertTrue(SCRIPT.is_file())
        self.assertTrue(os.access(SCRIPT, os.X_OK))
        sintaxe = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(sintaxe.returncode, 0, sintaxe.stderr)
        ajuda = subprocess.run(["bash", str(SCRIPT), "--ajuda"], capture_output=True, text=True)
        self.assertEqual(ajuda.returncode, 0, ajuda.stderr)
        self.assertIn("--sem-atalho", ajuda.stdout)
        self.assertIn("--recriar-venv", ajuda.stdout)
        self.assertIn("--remover", ajuda.stdout)
        self.assertIn("não usa sudo", ajuda.stdout)
        self.assertIn("menu de aplicativos", ajuda.stdout)

    def test_opcao_desconhecida_falha(self):
        proc = subprocess.run(
            ["bash", str(SCRIPT), "--opcao-que-nao-existe"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("opção desconhecida", proc.stderr)

    def test_remover_apenas_artefatos_instalados(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            home = base / "home"
            xdg_data = base / "xdg-data"
            launcher = home / ".local" / "bin" / "mandos-gui"
            desktop = xdg_data / "applications" / "mandos.desktop"
            icon = xdg_data / "icons" / "hicolor" / "scalable" / "apps" / "mandos.svg"
            for arquivo in (launcher, desktop, icon):
                arquivo.parent.mkdir(parents=True, exist_ok=True)
                arquivo.write_text("teste", encoding="utf-8")
            env = os.environ.copy()
            env.update({"HOME": str(home), "XDG_DATA_HOME": str(xdg_data)})
            proc = subprocess.run(
                ["bash", str(SCRIPT), "--remover"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(launcher.exists())
            self.assertFalse(desktop.exists())
            self.assertFalse(icon.exists())
            self.assertIn("removidos", proc.stdout)

    @unittest.skipUnless(
        sys.version_info >= (3, 12)
        and shutil.which("git") is not None
        and importlib.util.find_spec("setuptools") is not None
        and importlib.util.find_spec("cryptography") is not None
        and importlib.util.find_spec("gi") is not None,
        "requer Python 3.12+, git, setuptools, cryptography e PyGObject/GTK 3 do sistema",
    )
    def test_instalacao_e_atalho_em_ambiente_temporario(self):
        gtk = subprocess.run(
            [sys.executable, "-c", "import gi; gi.require_version('Gtk', '3.0'); from gi.repository import Gtk"],
            capture_output=True,
            text=True,
        )
        if gtk.returncode != 0:
            self.skipTest("GTK 3/PyGObject indisponível para o Python atual")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo = base / "repo"
            shutil.copytree(
                RAIZ / "mandos",
                repo / "mandos",
                ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
            )
            shutil.copytree(RAIZ / "scripts", repo / "scripts")
            shutil.copy2(RAIZ / "pyproject.toml", repo / "pyproject.toml")
            shutil.copy2(RAIZ / "README.md", repo / "README.md")
            home = base / "home"
            xdg_data = base / "xdg-data"
            xdg_config = base / "xdg-config"
            env = os.environ.copy()
            env.update(
                {
                    "HOME": str(home),
                    "XDG_DATA_HOME": str(xdg_data),
                    "XDG_CONFIG_HOME": str(xdg_config),
                    "PIP_DISABLE_PIP_VERSION_CHECK": "1",
                    "PIP_NO_INDEX": "1",
                }
            )
            # No ambiente de teste o HOME é temporário; expõe apenas a
            # site-packages do usuário atual para que o pip encontre a
            # dependência já verificada no skipUnless, sem acessar a rede.
            import cryptography

            site_usuario = str(Path(cryptography.__file__).resolve().parent.parent)
            env["PYTHONPATH"] = site_usuario
            env.pop("VIRTUAL_ENV", None)
            proc = subprocess.run(
                ["bash", str(repo / "scripts" / "instalar-gui.sh")],
                capture_output=True,
                text=True,
                env=env,
                timeout=180,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
            venv = repo / ".venv"
            self.assertIn("include-system-site-packages = true", (venv / "pyvenv.cfg").read_text(encoding="utf-8"))
            launcher = home / ".local" / "bin" / "mandos-gui"
            desktop = xdg_data / "applications" / "mandos.desktop"
            icon = xdg_data / "icons" / "hicolor" / "scalable" / "apps" / "mandos.svg"
            self.assertTrue(launcher.is_file())
            self.assertTrue(os.access(launcher, os.X_OK))
            self.assertIn("-m mandos gui", launcher.read_text(encoding="utf-8"))
            self.assertTrue(desktop.is_file())
            self.assertTrue(icon.is_file())
            conteudo = desktop.read_text(encoding="utf-8")
            self.assertIn("Type=Application", conteudo)
            self.assertIn(f'Exec="{launcher}"', conteudo)
            self.assertIn(f"Icon={icon}", conteudo)
            self.assertIn("Terminal=false", conteudo)
            self.assertFalse((home / "Desktop").exists())
            self.assertFalse((home / "Área de Trabalho").exists())
            versao = subprocess.run(
                [str(venv / "bin" / "mandos"), "--version"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(versao.returncode, 0, versao.stderr)
            self.assertIn("0.1.0", versao.stdout)


if __name__ == "__main__":
    unittest.main()
