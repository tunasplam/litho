#!/usr/bin/env bash
# Installs the PyInstaller-built litho binary system-wide: the executable
# to /usr/local/bin, the icon into the hicolor theme, and a .desktop entry
# so it shows up in the application launcher. Requires sudo.
#
# Uninstall: sudo rm /usr/local/bin/litho \
#   /usr/share/icons/hicolor/256x256/apps/litho.png \
#   /usr/share/applications/litho.desktop
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$ROOT/dist/litho"
ICON="$ROOT/assets/litho.png"
DESKTOP_FILE="$ROOT/assets/litho.desktop"

if [[ ! -x "$BIN" ]]; then
    echo "litho: no build at $BIN — run 'uv run pyinstaller litho.spec' first" >&2
    exit 1
fi

sudo install -Dm755 "$BIN" /usr/local/bin/litho
sudo install -Dm644 "$ICON" /usr/share/icons/hicolor/256x256/apps/litho.png
sudo install -Dm644 "$DESKTOP_FILE" /usr/share/applications/litho.desktop

command -v update-desktop-database >/dev/null 2>&1 && sudo update-desktop-database /usr/share/applications
command -v gtk-update-icon-cache >/dev/null 2>&1 && sudo gtk-update-icon-cache -f /usr/share/icons/hicolor

echo "Installed. Launch with 'litho' or from your application menu."
