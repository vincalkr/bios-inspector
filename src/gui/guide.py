"""Pannello "Guida" riutilizzato da Vista BIOS ed Elenco."""
from gi.repository import Gtk, Pango

import knowledge
from i18n import _

RISK_CSS = {'low': 'guide-risk-low', 'medium': 'guide-risk-medium', 'high': 'guide-risk-high'}


def _norm(s):
    return (s or '').strip().lower()


def matches(recommended, current_label):
    """Il valore attuale corrisponde al consigliato? (es. 'Auto / Enabled' accetta entrambi)"""
    if current_label is None: return None
    options = [_norm(x) for x in recommended.replace(' o ', ' / ').split('/')]
    return _norm(current_label) in options


def build(item, current_label, dark=False):
    """Widget con la guida per l'opzione, o None se non c'è una voce."""
    e = knowledge.lookup(item['name'])
    if not e: return None
    t = knowledge.text(e)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, css_classes=['guide'] + (['guide-dark'] if dark else []))

    head = Gtk.Box(spacing=8)
    head.append(Gtk.Label(label='💡 ' + _('Guida'), css_classes=['guide-title'], xalign=0))
    head.append(Gtk.Label(label=knowledge.category_label(e['category']), css_classes=['guide-tag']))
    head.append(Gtk.Label(label=knowledge.risk_label(e['risk']), css_classes=['guide-tag', RISK_CSS.get(e['risk'], '')]))
    box.append(head)

    for txt, css in ((t['summary'], 'guide-summary'), (t['details'], 'guide-details')):
        box.append(Gtk.Label(label=txt, wrap=True, xalign=0, selectable=True, css_classes=[css],
                             wrap_mode=Pango.WrapMode.WORD_CHAR))
    for tip in t.get('tips') or []:
        box.append(Gtk.Label(label='• ' + tip, wrap=True, xalign=0, selectable=True, css_classes=['guide-tip']))

    rec = e.get('recommend') or {}
    if rec:
        grid = Gtk.Grid(column_spacing=12, row_spacing=2, css_classes=['guide-rec'])
        grid.attach(Gtk.Label(label=_('Valore consigliato'), xalign=0, css_classes=['guide-subtitle']), 0, 0, 2, 1)
        for i, use in enumerate(u for u in knowledge.USES if u in rec):
            ok = matches(rec[use], current_label)
            mark = '' if ok is None else (' ✓' if ok else '')
            grid.attach(Gtk.Label(label=knowledge.use_label(use), xalign=0, css_classes=['guide-use']), 0, i + 1, 1, 1)
            grid.attach(Gtk.Label(label=rec[use] + mark, xalign=0,
                                  css_classes=['guide-val'] + (['guide-ok'] if ok else [])), 1, i + 1, 1, 1)
        box.append(grid)
        general = rec.get('general')
        if general and matches(general, current_label) is False:
            box.append(Gtk.Label(label=_('Il valore attuale ({c}) è diverso da quello consigliato per l\'uso generale.').format(c=current_label),
                                 wrap=True, xalign=0, css_classes=['guide-warn']))

    related = [r for r in (knowledge.entry(x) for x in e.get('related') or []) if r]
    if related:
        names = ', '.join(_first_name(r) for r in related)
        box.append(Gtk.Label(label=_('Vedi anche: {n}').format(n=names), wrap=True, xalign=0, css_classes=['guide-related']))
    box.append(Gtk.Label(label=_('Indicazioni generali di BIOS Inspector: verifica sempre con il manuale della tua scheda.'),
                         wrap=True, xalign=0, css_classes=['guide-note']))
    return box


def _first_name(e):
    """Nome leggibile di una voce: il primo pattern ripulito dalle espressioni regolari."""
    import re
    p = e['match'][0]
    return re.sub(r'[\^\$\\\(\)\?\|\[\]\.\*\+]', '', p.split('|')[0]).replace('(R)', '').strip()
