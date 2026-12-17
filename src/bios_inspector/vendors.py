"""Produttori: riconoscimento da DMI, download diretto (dove possibile) o pagina di supporto."""
import os, re, urllib.parse

from .paths import WORK_DIR
from .i18n import _
from .util import fetch

# chiave, nomi riconosciuti nel DMI, dominio del sito di supporto
VENDORS = [
    ('msi', ('micro-star', 'msi'), 'msi.com'),
    ('asus', ('asustek', 'asus'), 'asus.com'),
    ('gigabyte', ('gigabyte',), 'gigabyte.com'),
    ('asrock', ('asrock',), 'asrock.com'),
    ('dell', ('dell',), 'dell.com'),
    ('lenovo', ('lenovo',), 'lenovo.com'),
    ('hp', ('hewlett', 'hp'), 'hp.com'),
    ('acer', ('acer',), 'acer.com'),
    ('framework', ('framework',), 'frame.work'),
    ('supermicro', ('supermicro',), 'supermicro.com'),
    ('biostar', ('biostar',), 'biostar.com.tw'),
]

GENERIC = {'', 'default string', 'to be filled by o.e.m.', 'system manufacturer', 'system product name', 'o.e.m.'}


def _clean(s):
    return '' if (s or '').strip().lower() in GENERIC else (s or '').strip()


def vendor_info(dmi):
    """Produttore, modello e versione BIOS, con come ottenere il file del BIOS."""
    raw_vendor = _clean(dmi.get('board_vendor')) or _clean(dmi.get('sys_vendor'))
    board = _clean(dmi.get('board_name')) or _clean(dmi.get('product_name'))
    low = raw_vendor.lower()
    key, domain = None, None
    for k, names, dom in VENDORS:
        if any(re.search(r'\b' + re.escape(n), low) for n in names):
            key, domain = k, dom; break
    info = dict(key=key, vendor=raw_vendor or '?', board=board or '?',
                version=dmi.get('bios_version', ''), bios_vendor=dmi.get('bios_vendor', ''),
                download=None, board_code=None, support_url=None)
    if key == 'msi':
        m = re.search(r'MS-(\w{4})', (dmi.get('product_name') or '') + ' ' + (dmi.get('board_name') or ''))
        if m:
            info['board_code'] = m.group(1).upper()
            info['download'] = 'msi'
    query = f'{raw_vendor} {board} BIOS download'
    if domain: query += f' site:{domain}'
    info['support_url'] = 'https://duckduckgo.com/?q=' + urllib.parse.quote(query)
    return info


def msi_version(bios_version):
    """'1.L1' -> '1L1' (nome del file MSI: 7E12v1L1.zip)."""
    return (bios_version or '').replace('.', '').strip()


def download_msi(version, board):
    """Scarica il pacchetto BIOS MSI per scheda e versione; restituisce il percorso dello zip."""
    os.makedirs(WORK_DIR, exist_ok=True)
    name = f'{board}v{msi_version(version)}.zip'
    return fetch(f'https://download.msi.com/bos_exe/mb/{name}', os.path.join(WORK_DIR, name))


def can_download(info):
    return info.get('download') == 'msi'


def download(info, version=None):
    """Scarica il BIOS del produttore se supportato (oggi: MSI)."""
    if info.get('download') == 'msi':
        return download_msi(version or info['version'], info['board_code'])
    raise RuntimeError(_('Download automatico non disponibile per {p}: scarica il BIOS dal sito del produttore e importalo.')
                       .format(p=info['vendor']))
