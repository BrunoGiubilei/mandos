#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Roda a suíte de testes (unittest) e verifica a compilação do pacote.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m compileall -q mandos
python3 -m unittest discover -s testes -v
