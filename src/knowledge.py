"""Guida alle opzioni del BIOS: spiegazioni in parole semplici, valori consigliati per uso,
rischio e opzioni collegate. I contenuti sono in guides/options.json (italiano e inglese)
e vengono abbinati alle opzioni per nome, quindi valgono anche per BIOS di altri produttori.
"""
import json, os, re

import i18n
from i18n import _

_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'guides')
_entries, _compiled = None, None

USES = ('general', 'gaming', 'virt', 'efficiency')


def use_label(u):
    return {'general': _('Uso generale'), 'gaming': _('Gaming'), 'virt': _('Virtualizzazione / Linux'),
            'efficiency': _('Risparmio energetico')}.get(u, u)


def risk_label(r):
    return {'low': _('rischio basso'), 'medium': _('rischio medio'), 'high': _('rischio alto')}.get(r, r)


def category_label(c):
    return {'virt': _('Virtualizzazione'), 'pcie': _('PCIe e scheda video'), 'boot': _('Avvio'),
            'memory': _('Memoria'), 'voltage': _('Tensioni'), 'cpu': _('CPU e prestazioni'),
            'power': _('Energia'), 'security': _('Sicurezza'), 'devices': _('Periferiche')}.get(c, c)


def _load():
    global _entries, _compiled
    if _entries is None:
        with open(os.path.join(_DIR, 'options.json'), encoding='utf-8') as f:
            _entries = json.load(f)
        _compiled = [(e, [re.compile(p, re.I) for p in e['match']]) for e in _entries]
    return _entries


def entry(eid):
    return next((e for e in _load() if e['id'] == eid), None)


def lookup(name):
    """Voce della guida per il nome di un'opzione, o None."""
    _load()
    n = (name or '').strip()
    for e, pats in _compiled:
        if any(p.search(n) for p in pats):
            return e
    return None


def text(e):
    """Testi della voce nella lingua corrente (inglese se la lingua non ha una traduzione)."""
    lang = i18n.current()
    return e.get(lang) or e.get('en') or e.get('it')
