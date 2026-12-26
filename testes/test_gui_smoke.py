# SPDX-License-Identifier: MIT
"""Teste de fumaça condicional da GUI GTK 3 em display virtual Broadway.

Não abre janela no display do usuário: inicia um ``broadwayd`` isolado em um
diretório de runtime temporário e executa a janela em subprocesso. Se GTK 3,
PyGObject ou ``broadwayd`` não estiverem disponíveis, o teste é pulado.
"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

from apoio import CasoMandos, repo_com_achado

RAIZ = Path(__file__).resolve().parents[1]


def _gtk_disponivel() -> bool:
    if shutil.which("broadwayd") is None:
        return False
    codigo = (
        "import gi\n"
        "gi.require_version('Gtk', '3.0')\n"
        "from gi.repository import Gtk\n"
        "print(Gtk.get_major_version(), Gtk.get_minor_version())\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", codigo],
            capture_output=True,
            text=True,
            timeout=15,
            env={**os.environ, "PYTHONPATH": str(RAIZ) + os.pathsep + os.environ.get("PYTHONPATH", "")},
        )
    except Exception:
        return False
    return proc.returncode == 0


def _porta_livre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


SCRIPT_CLIENTE = r"""
import os
import sys
import traceback

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk

from mandos import armazenamento
from mandos.gui.dialogos import DialogoChaves, DialogoNorma, DialogoSnapshot, DialogoVerificacao
from mandos.gui.janela import JanelaMandos

RUN_ID = os.environ["MANDOS_SMOKE_RUN"]
falhas = []


def verificar(condicao, mensagem):
    if not condicao:
        falhas.append(mensagem)


def activate(app):
    janela = None
    try:
        janela = JanelaMandos(app, run_inicial=RUN_ID)
        verificar(janela.run_id_atual == RUN_ID, f"run selecionada incorreta: {janela.run_id_atual}")
        verificar(set(janela.gates_atuais) == {"G1", "G2", "G3", "G4", "G5", "G6"}, "gates ausentes")
        verificar(janela.entry_revisor.get_text() == "", "revisor foi preenchido automaticamente")
        verificar(len(janela.lista_runs.get_children()) == 1, "lista de execuções inesperada")

        janela.mostrar_aba("achados")
        tela_achados = janela.pagina_achados
        verificar(bool(tela_achados.achado_selecionado), "nenhum achado selecionado")
        verificar(tela_achados.combo_decisao.get_active() == 0, "decisão real foi pré-selecionada")

        # decisão sem revisor precisa falhar com mensagem explícita, sem gravar
        tela_achados.combo_decisao.set_active(1)
        tela_achados.texto_justificativa.get_buffer().set_text("Avaliado no teste de fumaça.")
        tela_achados._salvar()
        verificar(
            "revisora" in tela_achados.lbl_erro.get_text().lower(),
            f"erro de revisor ausente não exibido: {tela_achados.lbl_erro.get_text()!r}",
        )
        verificar(not (janela.run_atual.get("revisao") or {}).get("decisoes"), "decisão foi gravada sem revisor")

        # com revisor explícito, a decisão é salva e recarregada do disco
        janela.entry_revisor.set_text("Pessoa Smoke")
        tela_achados._salvar()
        run = armazenamento.carregar_run(RUN_ID)
        decisoes = (run.get("revisao") or {}).get("decisoes") or []
        verificar(len(decisoes) == 1, f"decisão não persistiu: {decisoes}")
        verificar(janela.entry_revisor.get_text() == "Pessoa Smoke", "revisor perdido após recarregar")

        # confirmação G5 pela aba Revisão
        janela.mostrar_aba("revisao")
        tela_rev = janela.pagina_revisao
        tela_rev._checks["achados"].set_active(True)
        tela_rev._textos["achados"].get_buffer().set_text("Achados revisados no teste.")
        tela_rev._salvar_confirmacao("achados")
        verificar(janela.gates_atuais["G5"]["atendido"], "G5 não foi atendido após confirmação")
        verificar(not janela.pagina_emissao.botao_emitir.get_sensitive(), "emissão liberada com G3/G4 pendentes")

        # demais abas e diálogos devem construir sem erro
        for nome in ("resumo", "emissao", "achados", "revisao"):
            janela.mostrar_aba(nome)
        for fabrica in (
            lambda: DialogoSnapshot(janela, lambda _d: None),
            lambda: DialogoVerificacao(janela, run_atual=RUN_ID, ao_usar_run=lambda: None),
            lambda: DialogoChaves(janela),
            lambda: DialogoNorma(janela),
        ):
            dialogo = fabrica()
            dialogo.destroy()
    except Exception:
        falhas.append(traceback.format_exc())
    finally:
        if janela is not None:
            janela.destroy()
        app.quit()


app = Gtk.Application(application_id="org.mandos.gui.smoke", flags=Gio.ApplicationFlags.NON_UNIQUE)
app.connect("activate", activate)
app.run([])
if falhas:
    print("FALHAS:\n" + "\n".join(falhas), file=sys.stderr)
    raise SystemExit(1)
print("SMOKE_OK")
"""


@unittest.skipUnless(
    _gtk_disponivel(),
    "GUI GTK 3 ou broadwayd indisponíveis; teste de fumaça pulado",
)
class TestGuiSmokeBroadway(CasoMandos):
    def test_janela_refresh_e_revisao_em_display_virtual(self):
        repo = self.criar_repo(repo_com_achado())
        self.snapshot(repo, "run-smoke")
        self.analisar("run-smoke")

        runtime = self.tmp / "runtime"
        runtime.mkdir(mode=0o700)
        porta = _porta_livre()
        display = ":5"
        env = dict(os.environ)
        env["PYTHONPATH"] = str(RAIZ) + os.pathsep + env.get("PYTHONPATH", "")
        env["XDG_DATA_HOME"] = str(self.tmp / "data")
        env["XDG_CONFIG_HOME"] = str(self.tmp / "config")
        env["XDG_RUNTIME_DIR"] = str(runtime)
        env["GDK_BACKEND"] = "broadway"
        env["BROADWAY_DISPLAY"] = display
        env["MANDOS_SMOKE_RUN"] = "run-smoke"
        for chave in ("DISPLAY", "WAYLAND_DISPLAY"):
            env.pop(chave, None)

        log = self.tmp / "broadwayd.log"
        with log.open("w", encoding="utf-8") as log_file:
            servidor = subprocess.Popen(
                ["broadwayd", "-p", str(porta), display],
                stdout=log_file,
                stderr=subprocess.STDOUT,
                env=env,
            )
            try:
                # o socket do Broadway pode ser abstrato no Linux; aguarda um instante
                # e considera pronto se o processo continuar ativo.
                time.sleep(0.5)
                if servidor.poll() is not None:
                    self.skipTest(
                        "broadwayd não iniciou: " + log.read_text(encoding="utf-8", errors="replace")
                    )

                try:
                    proc = subprocess.run(
                        [sys.executable, "-c", SCRIPT_CLIENTE],
                        capture_output=True,
                        text=True,
                        env=env,
                        cwd=str(RAIZ),
                        timeout=30,
                    )
                except subprocess.TimeoutExpired as exc:
                    self.fail(
                        "cliente GUI excedeu o tempo limite: "
                        f"{exc.stderr or ''}\n{log.read_text(encoding='utf-8', errors='replace')}"
                    )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"stdout={proc.stdout}\nstderr={proc.stderr}\nbroadwayd={log.read_text(encoding='utf-8', errors='replace')}",
                )
                self.assertIn("SMOKE_OK", proc.stdout)
            finally:
                servidor.terminate()
                try:
                    servidor.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    servidor.kill()
                    servidor.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
