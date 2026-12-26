# SPDX-License-Identifier: MIT
"""Testes de importação tardia e falha amigável sem PyGObject/GTK."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _executar(codigo: str, *, env_extra: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
    env.pop("MANDOS_RUN_ID", None)
    if env_extra:
        env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-c", codigo],
        capture_output=True,
        text=True,
        env=env,
        cwd=str(RAIZ),
        timeout=20,
    )


class TestImportacaoGui(unittest.TestCase):
    def test_importar_cli_e_gui_nao_carrega_gi(self):
        codigo = (
            "import json, sys\n"
            "import mandos.cli\n"
            "antes = 'gi' in sys.modules\n"
            "import mandos.gui\n"
            "import mandos.gui.controladores\n"
            "depois = 'gi' in sys.modules\n"
            "print(json.dumps({'antes': antes, 'depois': depois}))\n"
        )
        proc = _executar(codigo)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        dados = json.loads(proc.stdout.strip())
        self.assertFalse(dados["antes"])
        self.assertFalse(dados["depois"])

    def test_gui_sem_gi_falha_com_orientacao_de_instalacao(self):
        codigo = (
            "import sys\n"
            "sys.modules['gi'] = None\n"
            "import mandos.gui\n"
            "rc = mandos.gui.main()\n"
            "print('RC', rc)\n"
        )
        proc = _executar(codigo)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("RC 1", proc.stdout)
        self.assertIn("GTK 3", proc.stderr)
        self.assertIn("PyGObject", proc.stderr)
        self.assertIn("python3-gi", proc.stderr)
        self.assertIn("CLI continuam funcionando", proc.stderr)

    def test_cli_gui_sem_display_retorna_erro_amigavel(self):
        env = dict(os.environ)
        env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
        env.pop("DISPLAY", None)
        env.pop("WAYLAND_DISPLAY", None)
        env.pop("BROADWAY_DISPLAY", None)
        env.pop("GDK_BACKEND", None)
        proc = subprocess.run(
            [sys.executable, "-m", "mandos", "gui"],
            capture_output=True,
            text=True,
            env=env,
            cwd=str(RAIZ),
            timeout=20,
        )
        # Se o ambiente não tiver GTK instalado, a mensagem é a de instalação.
        saida = proc.stdout + proc.stderr
        self.assertEqual(proc.returncode, 1, saida)
        self.assertIn("Erro:", saida)
        self.assertTrue(
            "display" in saida.lower() or "GTK 3" in saida,
            f"mensagem inesperada: {saida}",
        )


if __name__ == "__main__":
    unittest.main()
