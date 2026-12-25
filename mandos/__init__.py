# SPDX-License-Identifier: MIT
"""Mandos: evidências, revisão humana e certificação de processo."""

from .core import Mandos
from .versao import ESQUEMA_CERTIFICADO, NORMA_PADRAO, NOME, VERSAO

__all__ = ["Mandos", "NOME", "VERSAO", "NORMA_PADRAO", "ESQUEMA_CERTIFICADO"]
