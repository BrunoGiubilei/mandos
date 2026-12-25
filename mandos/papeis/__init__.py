# SPDX-License-Identifier: MIT
"""Papéis da revisão Mandos: Aulë, Vairë, Oromë."""

from .aulie import Aule
from .vaire import Vairë
from .orome import Oromë

# Mandos (o selo) fica no pacote principal mandos,
# não neste pacote de papéis, para evitar import circular.
# Pode ser importado via: from mandos import Mandos
