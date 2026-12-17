#!/bin/sh
# Adds BIOS Inspector to the application menu (current user only).
# Aggiunge BIOS Inspector al menu applicazioni (solo utente corrente).
DIR="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/io.github.vincalkr.BiosInspector.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=BIOS Inspector
Comment=Every UEFI BIOS setup option, hidden ones included
Comment[it]=Tutte le opzioni del setup BIOS UEFI, anche nascoste
Exec="$DIR/bios-inspector"
Icon=computer-symbolic
Terminal=false
Categories=System;Utility;
StartupWMClass=io.github.vincalkr.BiosInspector
EOF
echo "Installed: search for 'BIOS Inspector' in your applications."
