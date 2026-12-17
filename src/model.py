"""Unisce menu IFR e variabili EFI nel modello dati usato da GUI, CLI e report."""
import datetime, os

from efivars import load_vars, unreadable
from ifr import parse_ifr, pick_ifr_files
from menu import build_menu
from paths import EFIVARS_DIR, IFR_DIR
from system import cpu_info, cpu_variant, read_dmi, variant_tags
from vendors import vendor_info


def collect(ifr_dir=IFR_DIR, efivars=EFIVARS_DIR):
    """Restituisce (meta, rows, menu): tutte le opzioni con valore attuale e l'albero dei menu."""
    items, formsets = [], []
    for f in pick_ifr_files(ifr_dir):
        i, fsl = parse_ifr(f, os.path.basename(f).split('__')[0])
        items += i; formsets += fsl
    vars_ = load_vars(efivars)
    variant = cpu_variant()
    seen, rows = set(), []
    for it in items:
        data = vars_.get((it['var'], it['guid'])) if it['var'] else None
        val = None
        if data is not None and it['off'] + it['size'] <= len(data):
            val = int.from_bytes(data[it['off']:it['off'] + it['size']], 'little')
        it['value'] = val
        it['present'] = data is not None
        it['changed'] = val is not None and it['default'] is not None and val != it['default']
        tags = variant_tags(it['module']) | variant_tags(it['var'] or '')
        it['other'] = bool(variant and tags and variant not in tags)
        key = (it['var'], it['guid'], it['off'], it['name'])
        if key in seen: continue
        seen.add(key)
        rows.append(it)
    dmi = read_dmi()
    needed = {(it['var'], it['guid']) for it in items if it['var']}
    locked = unreadable(needed, efivars)          # variabili che richiedono root (raro)
    meta = dict(dmi=dmi, cpu=cpu_info()['name'], variant=variant, vendor=vendor_info(dmi), locked=locked,
                generated=datetime.datetime.now().strftime('%Y-%m-%d %H:%M'))
    return meta, rows, build_menu(formsets)


def label(r, v):
    """Testo leggibile per il valore v dell'opzione r."""
    if v is None: return None
    for name, val in r['opts']:
        if val == v: return name
    if r['kind'] == 'Numeric':
        return f'{v} (0x{v:X})' if v > 9 else str(v)
    return f'?? {v}'
