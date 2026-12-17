#!/bin/sh
# Crea dist/BIOS-Inspector-<versione>-x86_64.AppImage: un unico file eseguibile che contiene
# Python, GTK 4, libadwaita, UEFIExtract, IFRExtractor e l'icona.
#
#   packaging/build.sh
#
# Richiede: python3 con PyGObject/GTK4/libadwaita installati (vengono copiati nel bundle),
# connessione internet per scaricare PyInstaller, appimagetool e gli strumenti di estrazione.
# Tutto finisce in build/ (escluso da git). Nulla viene installato nel sistema.
set -eu

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="$ROOT/build"
DIST="$ROOT/dist"
APP_ID=io.github.vincalkr.BiosInspector
VERSION=$(sed -n "s/^__version__ = '\(.*\)'/\1/p" "$ROOT/src/version.py")
UEFITOOL_REL=A78
IFREXTRACTOR_REL=v1.6.1
mkdir -p "$BUILD" "$DIST"
cd "$BUILD"

echo "==> strumenti di build"
[ -x venv/bin/pyinstaller ] || { python3 -m venv --system-site-packages venv; venv/bin/pip install -q pyinstaller pyinstaller-hooks-contrib; }
[ -x appimagetool ] || { curl -fsSL -o appimagetool https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage; chmod +x appimagetool; }

echo "==> UEFIExtract e IFRExtractor (inclusi nel binario, con le loro licenze)"
mkdir -p tools
if [ ! -x tools/uefiextract ]; then
  curl -fsSL -o t.zip "https://github.com/LongSoft/UEFITool/releases/download/$UEFITOOL_REL/UEFIExtract_NE_${UEFITOOL_REL}_x64_linux.zip"
  python3 -c "import zipfile;z=zipfile.ZipFile('t.zip');n=[m for m in z.namelist() if m.lower().endswith('uefiextract')][0];open('tools/uefiextract','wb').write(z.read(n))"
  curl -fsSL -o tools/LICENSE.UEFITool "https://raw.githubusercontent.com/LongSoft/UEFITool/$UEFITOOL_REL/LICENSE.md"
fi
if [ ! -x tools/ifrextractor ]; then
  curl -fsSL -o t.zip "https://github.com/LongSoft/IFRExtractor-RS/releases/download/$IFREXTRACTOR_REL/ifrextractor_${IFREXTRACTOR_REL#v}_linux.zip"
  python3 -c "import zipfile;z=zipfile.ZipFile('t.zip');n=[m for m in z.namelist() if m.lower().endswith('ifrextractor')][0];open('tools/ifrextractor','wb').write(z.read(n))"
  curl -fsSL -o tools/LICENSE.IFRExtractor "https://raw.githubusercontent.com/LongSoft/IFRExtractor-RS/$IFREXTRACTOR_REL/LICENSE"
fi
chmod +x tools/uefiextract tools/ifrextractor; rm -f t.zip

echo "==> PyInstaller"
rm -rf pyi-dist pyi-work
venv/bin/pyinstaller --noconfirm --clean --log-level WARN \
  --distpath pyi-dist --workpath pyi-work "$ROOT/packaging/bios-inspector.spec"

echo "==> AppDir"
APPDIR="$BUILD/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/metainfo"
cp -a pyi-dist/bios-inspector "$APPDIR/usr/lib/bios-inspector"
for s in 48 128 256 512; do
  d="$APPDIR/usr/share/icons/hicolor/${s}x${s}/apps"; mkdir -p "$d"
  cp "$ROOT/assets/bios-inspector-$s.png" "$d/$APP_ID.png"
done
mkdir -p "$APPDIR/usr/share/icons/hicolor/scalable/apps"
cp "$ROOT/assets/bios-inspector.svg" "$APPDIR/usr/share/icons/hicolor/scalable/apps/$APP_ID.svg"
cp "$ROOT/assets/bios-inspector-256.png" "$APPDIR/$APP_ID.png"
ln -sf "$APP_ID.png" "$APPDIR/.DirIcon"
cp "$ROOT/packaging/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
cp "$ROOT/packaging/$APP_ID.desktop" "$APPDIR/usr/share/applications/"
sed "s/@VERSION@/$VERSION/" "$ROOT/packaging/$APP_ID.metainfo.xml" > "$APPDIR/usr/share/metainfo/$APP_ID.metainfo.xml"
cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/bios-inspector/bios-inspector" "$@"
EOF
chmod +x "$APPDIR/AppRun"

echo "==> AppImage"
OUT="$DIST/BIOS-Inspector-$VERSION-x86_64.AppImage"
# file temporaneo + rename: funziona anche se l'AppImage precedente è aperta
rm -f "$OUT.tmp"
ARCH=x86_64 ./appimagetool --no-appstream "$APPDIR" "$OUT.tmp" >/dev/null 2>&1 || ARCH=x86_64 ./appimagetool --no-appstream "$APPDIR" "$OUT.tmp"
mv -f "$OUT.tmp" "$OUT"
echo "Creato: $OUT ($(du -h "$OUT" | cut -f1))"
