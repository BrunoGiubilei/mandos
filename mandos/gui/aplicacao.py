# SPDX-License-Identifier: MIT
"""Inicialização da aplicação GTK 3 do Mandos."""

from __future__ import annotations

import sys

from ._gtk import Gio, Gtk


class AplicacaoMandos(Gtk.Application):
    def __init__(self, run_id: str | None = None) -> None:
        super().__init__(
            application_id="org.mandos.gui",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.run_inicial = run_id

    def do_activate(self) -> None:  # pragma: no cover - requer display
        from .janela import JanelaMandos

        janela = self.get_active_window()
        if janela is None:
            janela = JanelaMandos(self, run_inicial=self.run_inicial)
        janela.present()


def executar(run_id: str | None = None) -> int:
    """Verifica o display e executa o laço principal da GUI."""
    try:
        pronto, _argv = Gtk.init_check([])
    except Exception as exc:
        raise RuntimeError(
            f"Não foi possível inicializar o GTK 3: {exc}. Verifique se há um display "
            "gráfico disponível (DISPLAY, WAYLAND_DISPLAY ou GDK_BACKEND) e se o GTK 3 "
            "está instalado corretamente."
        ) from exc
    if not pronto:
        raise RuntimeError(
            "Nenhum display gráfico disponível para abrir a interface. Execute 'mandos gui' "
            "em uma sessão gráfica com DISPLAY ou WAYLAND_DISPLAY configurado."
        )
    app = AplicacaoMandos(run_id=run_id)
    return int(app.run(sys.argv[:1]) or 0)


__all__ = ["AplicacaoMandos", "executar"]
