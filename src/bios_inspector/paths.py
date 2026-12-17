"""Percorsi dei dati: data/ nella cartella del progetto (avvio dai sorgenti) oppure
~/.local/share/bios-inspector (installazione con pip). Si può forzare con BIOS_INSPECTOR_DATA."""
import os

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(os.path.dirname(PKG_DIR))  # radice del progetto (sopra src/)
if os.path.exists(os.path.join(PROJECT_DIR, 'pyproject.toml')):   # avviato dai sorgenti
    _default = os.path.join(PROJECT_DIR, 'data')
else:                                                               # installato con pip
    _default = os.path.join(os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share'), 'bios-inspector')
DATA_DIR = os.environ.get('BIOS_INSPECTOR_DATA') or _default
IFR_DIR = os.path.join(DATA_DIR, 'ifr')        # menu decodificati dal firmware
TOOLS_DIR = os.path.join(DATA_DIR, 'tools')    # uefiextract, ifrextractor
WORK_DIR = os.path.join(DATA_DIR, 'work')      # download e file temporanei
EFIVARS_DIR = '/sys/firmware/efi/efivars'
TEMPLATES_DIR = os.path.join(PKG_DIR, 'templates')
