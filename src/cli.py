"""Riga di comando: estrazione del BIOS ed export del report HTML.

  python3 -m bios_inspector                     report HTML con le definizioni già estratte
  python3 -m bios_inspector --info              mostra hardware, produttore e variante CPU
  python3 -m bios_inspector --bios FILE         rigenera da un BIOS (zip/exe/.CAP/.ROM/cartella)
  python3 -m bios_inspector --download          scarica il BIOS installato (MSI) e rigenera
  python3 -m bios_inspector --flash             legge la flash con flashrom (root) e rigenera

Istantanee della configurazione (per confronti dopo un reset del BIOS):
  python3 -m bios_inspector --snapshot "prima del reset"   salva i valori attuali
  python3 -m bios_inspector --snapshots                    elenca le istantanee
  python3 -m bios_inspector --compare                      ultima istantanea vs configurazione attuale
  python3 -m bios_inspector --compare A.json [B.json]      A vs attuale, oppure A vs B
"""
import argparse, os

from i18n import _
import firmware, ifr, model, report, snapshot, vendors
from paths import EFIVARS_DIR, IFR_DIR, PROJECT_DIR, WORK_DIR
from system import read_dmi, cpu_info, cpu_variant


def main():
    ap = argparse.ArgumentParser(prog="bios_inspector", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument('--bios', metavar='FILE', help='file del BIOS del produttore o immagine firmware')
    src.add_argument('--download', nargs='?', const='', metavar='VERSIONE',
                     help='scarica dal produttore (oggi MSI); senza versione usa quella installata')
    src.add_argument('--msi', metavar='VERSIONE', help=argparse.SUPPRESS)  # compatibilità
    src.add_argument('--flash', action='store_true', help='legge la flash della macchina con flashrom (sudo)')
    ap.add_argument('--board', help='codice scheda MSI (default: rilevato, es. 7E12)')
    ap.add_argument('--snapshot', nargs='?', const='', metavar='NOTA', help='salva un\'istantanea della configurazione attuale')
    ap.add_argument('--snapshots', action='store_true', help='elenca le istantanee salvate')
    ap.add_argument('--compare', nargs='*', metavar='FILE', help='confronta istantanee / configurazione attuale')
    ap.add_argument('--all', action='store_true', help='nel confronto include i menu di altre CPU')
    ap.add_argument('--explain', metavar='OPZIONE', help='spiega un\'opzione del BIOS con la guida integrata (es. "EXPO")')
    ap.add_argument('--info', action='store_true', help='mostra informazioni su hardware e produttore ed esce')
    ap.add_argument('--ifr', default=IFR_DIR, help='cartella degli IFR estratti')
    ap.add_argument('--efivars', default=EFIVARS_DIR, help='cartella delle variabili EFI')
    ap.add_argument('--out', default=os.path.join(PROJECT_DIR, 'report.html'), help='file HTML di output')
    a = ap.parse_args()

    if a.explain:
        import knowledge
        e = knowledge.lookup(a.explain)
        if not e:
            raise SystemExit(_('Nessuna voce della guida per «{n}».').format(n=a.explain))
        t = knowledge.text(e)
        print(f"{a.explain} — {knowledge.category_label(e['category'])}, {knowledge.risk_label(e['risk'])}\n")
        print(t['summary'] + '\n'); print(t['details'])
        for tip in t.get('tips') or []: print('  • ' + tip)
        if e.get('recommend'):
            print('\n' + _('Valore consigliato') + ':')
            for u in knowledge.USES:
                if u in e['recommend']: print(f"  {knowledge.use_label(u):26} {e['recommend'][u]}")
        return

    dmi = read_dmi(); vi = vendors.vendor_info(dmi); cpu = cpu_info()
    if a.info:
        print(f"Produttore : {vi['vendor']}  ({vi['key'] or 'non riconosciuto'})")
        print(f"Modello    : {vi['board']}" + (f"  [codice {vi['board_code']}]" if vi['board_code'] else ''))
        print(f"BIOS       : {vi['bios_vendor']} {vi['version']} ({dmi.get('bios_date')})")
        print(f"CPU        : {cpu['name']}  -> variante menu AMD: {cpu_variant(cpu) or 'n/a'}")
        print(f"Download   : {'automatico' if vendors.can_download(vi) else 'manuale'}  {vi['support_url']}")
        print(f"IFR        : {'presenti' if ifr.has_ifr(a.ifr) else 'assenti'} in {a.ifr}")
        return

    if a.msi is not None: a.download = a.msi
    if a.board: vi.update(board_code=a.board, download='msi')
    if a.download is not None:
        a.bios = vendors.download(vi, a.download or None)
    elif a.flash:
        os.makedirs(WORK_DIR, exist_ok=True)
        a.bios = firmware.dump_flash(os.path.join(WORK_DIR, 'flash.bin'), gui=False)
    if a.bios:
        firmware.extract(a.bios, a.ifr)
    if not ifr.has_ifr(a.ifr):
        raise SystemExit('Nessun IFR: esegui prima con --bios FILE, --download o --flash')
    if a.snapshots:
        for p, s in snapshot.list_snapshots():
            print(f"{s['created']}  BIOS {s['bios_version']:<6} {len(s['settings']):>5} opzioni  {s.get('note') or ''}\n    {p}")
        return
    meta, rows, menu = model.collect(a.ifr, a.efivars)
    if meta.get('locked'):
        import sys, efivars
        n = len(meta['locked'])
        if sys.stdin.isatty() and input(_('Variabili del setup leggibili solo da root: {n}. Leggerle con sudo? [S/n] ').format(n=n)).strip().lower() in ('', 's', 'si', 'sì', 'y', 'yes'):
            efivars.read_as_root(meta['locked'], gui=False)
            meta, rows, menu = model.collect(a.ifr, a.efivars)
        else:
            print(_('Attenzione: variabili non leggibili: {n}. Alcuni valori mancano.').format(n=n))
    if a.snapshot is not None:
        print('salvata:', snapshot.save(snapshot.build(meta, rows, menu, a.efivars, note=a.snapshot)))
        return
    if a.compare is not None:
        cur = lambda: snapshot.build(meta, rows, menu, a.efivars, note='attuale')
        if not a.compare:
            old = snapshot.latest()
            if not old: raise SystemExit('Nessuna istantanea salvata')
            new = cur()
        else:
            old = snapshot.load(a.compare[0])
            new = snapshot.load(a.compare[1]) if len(a.compare) > 1 else cur()
        print(f"Confronto: {old['created']} (BIOS {old['bios_version']})  ->  {new['created']} (BIOS {new['bios_version']})")
        diffs = [d for d in snapshot.compare(old, new) if a.all or not d['other']]
        if not diffs: print('Nessuna differenza.'); return
        for d in diffs:
            sym = {'changed': '~', 'added': '+', 'removed': '-'}[d['kind']]
            extra = '  (default)' if d.get('to_default') else ''
            print(f"{sym} {d['path']} › {d['name']}: {d['before']} -> {d['after']}{extra}")
        print(f"{len(diffs)} differenze")
        return
    report.export_html(meta, rows, a.out)
    print(f'{len(rows)} opzioni, {sum(r["value"] is not None for r in rows)} con valore letto -> {a.out}')
