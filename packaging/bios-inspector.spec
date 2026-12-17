# PyInstaller spec di BIOS Inspector (usato da packaging/build.sh).
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))
SRC = os.path.join(ROOT, 'src')
TOOLS = os.path.join(ROOT, 'build', 'tools')   # uefiextract, ifrextractor + licenze (preparati da build.sh)

datas = [
    (os.path.join(SRC, 'gui', 'style.css'), 'gui'),
    (os.path.join(SRC, 'locales'), 'locales'),
    (os.path.join(SRC, 'templates'), 'templates'),
    (os.path.join(SRC, 'guides'), 'guides'),
    (os.path.join(SRC, 'icons'), 'icons'),
    (TOOLS, 'tools'),
]

a = Analysis(
    [os.path.join(SRC, 'main.py')],
    pathex=[SRC],
    datas=datas,
    hiddenimports=['cli', 'gui.app', 'gui.window', 'gui.bios_view', 'gui.options_view', 'gui.snapshots_view', 'gui.guide', 'knowledge'],
    hooksconfig={
        'gi': {
            'module-versions': {'Gtk': '4.0', 'Gdk': '4.0', 'GdkPixbuf': '2.0'},
            'icons': ['Adwaita', 'hicolor'],
            'themes': ['Adwaita', 'Default'],
            'languages': ['it', 'en'],
        },
    },
    excludes=['tkinter', 'PyQt5', 'PyQt6', 'PySide6', 'numpy', 'gi.repository.Gtk3'],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='bios-inspector',
          console=False, strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name='bios-inspector', strip=False, upx=False)
