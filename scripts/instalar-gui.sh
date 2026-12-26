#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Prepara o ambiente virtual do Mandos, instala o projeto em modo editável e
# cria um lançador e uma entrada .desktop no menu de aplicativos.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
VENV_DIR="$REPO_ROOT/.venv"
PYTHON_BIN="${PYTHON:-python3}"

XDG_DATA_LOCAL="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$XDG_DATA_LOCAL/applications"
ICON_DIR="$XDG_DATA_LOCAL/icons/hicolor/scalable/apps"
ICON_PATH="$ICON_DIR/mandos.svg"
ICON_SOURCE="$SCRIPT_DIR/mandos.svg"
LAUNCHER_DIR="$HOME/.local/bin"
LAUNCHER="$LAUNCHER_DIR/mandos-gui"
DESKTOP_FILE="$APP_DIR/mandos.desktop"

RECRIAR_VENV=0
SEM_ATALHO=0
REMOVER=0

uso() {
  cat <<'EOF'
Uso: scripts/instalar-gui.sh [opções]

Prepara .venv com acesso aos pacotes do sistema, instala o Mandos em modo
editável e cria o lançador ~/.local/bin/mandos-gui e a entrada
~/.local/share/applications/mandos.desktop no menu de aplicativos.
O script não usa sudo nem instala pacotes do sistema.

Opções:
  --sem-atalho    Prepara apenas o ambiente virtual e a instalação
  --recriar-venv  Recria o diretório .venv antes de instalar
  --remover       Remove o lançador, o ícone e a entrada .desktop instalados
  -h, --ajuda     Mostra esta ajuda

Requisitos do sistema:
  Python 3.12 ou superior, GTK 3 e PyGObject. Exemplos de pacotes:
  Debian/Ubuntu: python3-gi gir1.2-gtk-3.0
  Fedora: python-gobject gtk3
  Arch: python-gobject gtk3
EOF
}

for argumento in "$@"; do
  case "$argumento" in
    -h|--ajuda)
      uso
      exit 0
      ;;
    --sem-atalho)
      SEM_ATALHO=1
      ;;
    --recriar-venv)
      RECRIAR_VENV=1
      ;;
    --remover)
      REMOVER=1
      ;;
    *)
      echo "Erro: opção desconhecida: $argumento" >&2
      echo "Use --ajuda para ver as opções disponíveis." >&2
      exit 2
      ;;
  esac
done

if [[ "$REMOVER" -eq 1 ]]; then
  rm -f -- "$LAUNCHER" "$DESKTOP_FILE" "$ICON_PATH"
  if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "$APP_DIR" ]]; then
    update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
  fi
  echo "Atalho, ícone e lançador do Mandos removidos."
  echo "O ambiente virtual em $VENV_DIR foi mantido."
  exit 0
fi

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Erro: '$PYTHON_BIN' não foi encontrado no PATH. Instale Python 3.12 ou superior." >&2
  exit 1
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo "Erro: o Mandos requer Python 3.12 ou superior." >&2
  "$PYTHON_BIN" --version >&2 || true
  exit 1
fi

if ! command -v git >/dev/null 2>&1; then
  echo "Aviso: git não foi encontrado no PATH; snapshots de repositórios Git não funcionarão até instalá-lo." >&2
fi

if ! "$PYTHON_BIN" -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
  cat >&2 <<'EOF'
Erro: GTK 3 e PyGObject não estão disponíveis para o Python do sistema.
Instale os pacotes da sua distribuição e execute o script novamente:
  Debian/Ubuntu: python3-gi gir1.2-gtk-3.0
  Fedora: python-gobject gtk3
  Arch: python-gobject gtk3
A CLI continua funcionando sem GTK; para usá-la, crie um venv comum e rode pip install -e .
EOF
  exit 1
fi

if [[ "$RECRIAR_VENV" -eq 1 && -d "$VENV_DIR" ]]; then
  echo "Removendo ambiente virtual existente em $VENV_DIR..."
  rm -rf -- "$VENV_DIR"
fi

if [[ -d "$VENV_DIR" ]] && ! grep -q '^include-system-site-packages = true$' "$VENV_DIR/pyvenv.cfg" 2>/dev/null; then
  echo "O .venv existente não tem acesso aos pacotes do sistema (necessário para o GTK); recriando..."
  rm -rf -- "$VENV_DIR"
fi

if [[ ! -d "$VENV_DIR" ]]; then
  echo "Criando ambiente virtual em $VENV_DIR..."
  "$PYTHON_BIN" -m venv --system-site-packages "$VENV_DIR"
fi

VENV_PY="$VENV_DIR/bin/python"
if [[ ! -x "$VENV_PY" ]]; then
  echo "Erro: não foi possível localizar o interpretador do ambiente virtual em $VENV_PY." >&2
  exit 1
fi

cd -- "$REPO_ROOT"
echo "Instalando o Mandos em modo editável..."
if "$VENV_PY" -c 'import setuptools' >/dev/null 2>&1; then
  if ! "$VENV_PY" -m pip install --no-build-isolation -e .; then
    echo "Falha com --no-build-isolation; tentando novamente com isolamento de build..." >&2
    "$VENV_PY" -m pip install -e .
  fi
else
  "$VENV_PY" -m pip install -e .
fi

"$VENV_PY" -m compileall -q mandos
"$VENV_DIR/bin/mandos" --version >/dev/null
"$VENV_PY" -c 'import gi; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk; import mandos.gui.aplicacao'

if [[ "$SEM_ATALHO" -eq 1 ]]; then
  echo
  echo "Ambiente pronto em $VENV_DIR (nenhum atalho foi criado)."
  echo "CLI:      $VENV_DIR/bin/mandos --help"
  echo "GUI:      $VENV_DIR/bin/python -m mandos gui"
  exit 0
fi

mkdir -p -- "$LAUNCHER_DIR" "$APP_DIR" "$ICON_DIR"
{
  printf '%s\n' '#!/usr/bin/env bash'
  printf 'exec %q -m mandos gui "$@"\n' "$VENV_PY"
} > "$LAUNCHER"
chmod 0755 "$LAUNCHER"

cp -- "$ICON_SOURCE" "$ICON_PATH"
chmod 0644 "$ICON_PATH"

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Mandos
Name[pt_BR]=Mandos
Name[es]=Mandos
Comment=Human review, static analysis and signed certificates
Comment[pt_BR]=Revisão humana, análise estática e certificados assinados
Comment[es]=Revisión humana, análisis estático y certificados firmados
Exec="$LAUNCHER"
Icon=$ICON_PATH
Terminal=false
Categories=Development;Utility;
Keywords=snapshot;review;certificate;audit;
Keywords[pt_BR]=snapshot;revisão;certificado;auditoria;
Keywords[es]=snapshot;revisión;certificado;auditoría;
StartupNotify=true
EOF
chmod 0644 "$DESKTOP_FILE"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi

echo
echo "Mandos instalado e atalho criado no menu de aplicativos."
echo "  Menu:     procure por \"Mandos\" (${DESKTOP_FILE})"
echo "  Lançador: ${LAUNCHER}"
echo "  CLI:      ${VENV_DIR}/bin/mandos --help"
echo "  GUI:      ${VENV_DIR}/bin/python -m mandos gui"
