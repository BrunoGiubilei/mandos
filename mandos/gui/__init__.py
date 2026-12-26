# SPDX-License-Identifier: MIT
"""Interface gráfica GTK 3 do Mandos (dependência opcional).

Importar este pacote não carrega ``gi``/GTK. A inicialização acontece apenas
ao chamar :func:`main`, permitindo que a CLI funcione sem PyGObject instalado.
"""

from __future__ import annotations

import sys

MENSAGEM_GTK_AUSENTE = (
    "A interface gráfica requer GTK 3 e PyGObject, que não estão disponíveis "
    "neste ambiente. Instale os pacotes do sistema (por exemplo, "
    "'python3-gi' e 'gir1.2-gtk-3.0' no Debian/Ubuntu ou 'python-gobject' e "
    "'gtk3' no Fedora) e execute 'mandos gui' novamente. "
    "Os demais comandos da CLI continuam funcionando sem GTK."
)


def main(run_id: str | None = None) -> int:
    """Abre a interface gráfica GTK 3. Retorna o código de saída da aplicação."""
    try:
        from .aplicacao import executar

        return executar(run_id=run_id)
    except (ImportError, ValueError) as exc:
        print(f"Erro: {MENSAGEM_GTK_AUSENTE} ({exc})", file=sys.stderr)
        return 1
    except RuntimeError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


__all__ = ["main", "MENSAGEM_GTK_AUSENTE"]
