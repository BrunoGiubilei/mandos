# SPDX-License-Identifier: MIT
"""Papéis da revisão Mandos: Aulë, Vairë, Oromë."""

from .aulie import Aule, Aulë
from .vaire import Vaire, Vairë
from .orome import Orome, Oromë

# Mandos (o selo) fica no pacote principal mandos,
# não neste pacote de papéis, para evitar import circular.
# Pode ser importado via: from mandos import Mandos

__all__ = ["Aule", "Aulë", "Vaire", "Vairë", "Orome", "Oromë"]
