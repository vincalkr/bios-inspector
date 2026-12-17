#!/bin/sh
# Adds BIOS Inspector to the application menu (current user only), with its icon.
# Aggiunge BIOS Inspector al menu applicazioni (solo utente corrente), con l'icona.
#   ./install.sh                         -> uses the sources in this folder / usa i sorgenti
#   ./install.sh BIOS-Inspector-*.AppImage -> uses the AppImage / usa l'AppImage
DIR="$(cd "$(dirname "$0")" && pwd)"
APP_ID=io.github.vincalkr.BiosInspector
if [ -n "$1" ]; then EXEC="$(readlink -f "$1")"; chmod +x "$EXEC"; else EXEC="$DIR/bios-inspector"; fi
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor"
mkdir -p "$APPS" "$ICONS/scalable/apps"
cp "$DIR/assets/bios-inspector.svg" "$ICONS/scalable/apps/$APP_ID.svg"
for s in 48 128 256 512; do mkdir -p "$ICONS/${s}x${s}/apps"; cp "$DIR/assets/bios-inspector-$s.png" "$ICONS/${s}x${s}/apps/$APP_ID.png"; done
sed "s|^Exec=.*|Exec=\"$EXEC\"|" "$DIR/packaging/$APP_ID.desktop" > "$APPS/$APP_ID.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database -q "$APPS" || true
echo "Installed: search for 'BIOS Inspector' in your applications."
