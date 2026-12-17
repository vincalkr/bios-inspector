"""Istantanee della configurazione BIOS e confronto.

Un'istantanea è un file JSON in data/snapshots/ con:
- meta: data, scheda, versione BIOS, CPU
- settings: ogni opzione con valore e testo leggibile, pagina del menu e posizione (variabile/offset)
- raw: copia esatta (base64) delle variabili EFI usate dal setup, per confronti byte per byte
  e come riferimento in caso di reset.

Il confronto abbina le opzioni per variabile+offset+nome; se la versione BIOS è diversa
(gli offset possono cambiare) ripiega su modulo+pagina+nome.
"""
import base64, datetime, glob, json, os, re

from .efivars import load_vars
from .model import label
from .paths import DATA_DIR, EFIVARS_DIR

SNAP_DIR = os.path.join(DATA_DIR, 'snapshots')


def _key(s):
    return (s['var'], s['guid'], s['off'], s['size'], s['name'])


def _soft_key(s):
    return (s['module'], s.get('path') or s['form'], s['name'])


def build(meta, rows, menu=None, efivars=EFIVARS_DIR, note=''):
    settings = []
    for r in rows:
        if r['value'] is None: continue
        ref = menu.locate(r) if menu else None
        path = ' › '.join(n for n, _ in menu.path(ref)) if ref else ''
        settings.append(dict(module=r['module'], form=r['form'], path=path, name=r['name'],
                             var=r['var'], guid=r['guid'], off=r['off'], size=r['size'],
                             value=r['value'], text=label(r, r['value']),
                             default=r['default'], other=r.get('other', False)))
    used = {(r['var'], r['guid']) for r in rows if r['value'] is not None}
    raw = {f'{n}-{g}': base64.b64encode(data).decode()
           for (n, g), data in load_vars(efivars).items() if (n, g) in used}
    dmi = meta['dmi']
    return dict(format=1, note=note,
                created=datetime.datetime.now().isoformat(timespec='seconds'),
                board=dmi.get('board_name'), bios_version=dmi.get('bios_version'),
                bios_date=dmi.get('bios_date'), cpu=meta.get('cpu'),
                settings=settings, raw=raw)


def save(snap, name=None):
    os.makedirs(SNAP_DIR, exist_ok=True)
    stamp = snap['created'].replace(':', '').replace('-', '').replace('T', '_')
    slug = re.sub(r'[^A-Za-z0-9_.-]+', '-', name or snap.get('note') or '').strip('-')
    fn = f"{stamp}_BIOS-{snap['bios_version'] or 'x'}" + (f'_{slug}' if slug else '') + '.json'
    path = os.path.join(SNAP_DIR, fn)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(snap, f, ensure_ascii=False, indent=1)
    return path


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def list_snapshots():
    """[(percorso, snapshot senza 'raw')] dalla più recente."""
    out = []
    for p in sorted(glob.glob(os.path.join(SNAP_DIR, '*.json')), reverse=True):
        try:
            s = load(p); s.pop('raw', None); out.append((p, s))
        except (OSError, ValueError):
            pass
    return out


def same_settings(a, b):
    """True se tutte le opzioni hanno lo stesso valore (ignora variabili che cambiano a ogni avvio)."""
    return {_key(x): x['value'] for x in a['settings']} == {_key(x): x['value'] for x in b['settings']}


def compare(old, new):
    """Differenze tra due istantanee (o tra un'istantanea e lo stato attuale costruito con build()).
    Restituisce lista di dict(kind=changed|added|removed, name, path, module, before, after, var, off)."""
    same_bios = old.get('bios_version') == new.get('bios_version')
    keyf = _key if same_bios else _soft_key
    a = {keyf(s): s for s in old['settings']}
    b = {keyf(s): s for s in new['settings']}
    diffs = []
    for k, s in b.items():
        o = a.get(k)
        if o is None:
            diffs.append(dict(kind='added', before=None, after=s['text'], **_where(s)))
        elif o['value'] != s['value']:
            diffs.append(dict(kind='changed', before=o['text'], after=s['text'],
                              to_default=s['value'] == s['default'], **_where(s)))
    for k, o in a.items():
        if k not in b:
            diffs.append(dict(kind='removed', before=o['text'], after=None, **_where(o)))
    order = {'changed': 0, 'added': 1, 'removed': 2}
    diffs.sort(key=lambda d: (order[d['kind']], d['other'], d['path'] or d['module'], d['name']))
    return diffs


def _where(s):
    return dict(name=s['name'], path=s.get('path') or f"{s['module']} › {s['form']}", module=s['module'],
                var=s['var'], off=s['off'], other=s.get('other', False))


def latest():
    snaps = list_snapshots()
    return load(snaps[0][0]) if snaps else None


def auto_snapshot(meta, rows, menu):
    """Salva un'istantanea se la configurazione è diversa dall'ultima salvata.
    Restituisce (percorso o None, differenze rispetto all'ultima)."""
    cur = build(meta, rows, menu, note='auto')
    last = latest()
    if last and same_settings(last, cur):
        return None, []
    diffs = compare(last, cur) if last else []
    return save(cur), diffs
