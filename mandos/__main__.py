# SPDX-License-Identifier: MIT
"""Permite executar o Mandos com ``python3 -m mandos``."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
