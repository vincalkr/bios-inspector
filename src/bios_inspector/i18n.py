"""Traduzioni dell'interfaccia.

I testi nel codice sono in italiano e passano da _(). Le altre lingue sono in
bios_inspector/locales/<codice>.json ({"testo italiano": "traduzione"}).
Per aggiungere una lingua basta creare un nuovo file JSON con le stesse chiavi.

Lingua scelta, in ordine: variabile BIOS_INSPECTOR_LANG, impostazione salvata
(data/settings.json), lingua del sistema, italiano.
"""
import glob, json, locale, os

from .paths import DATA_DIR

LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'locales')
SETTINGS = os.path.join(DATA_DIR, 'settings.json')
SOURCE_LANG = 'it'
NAMES = {'it': 'Italiano', 'en': 'English', 'de': 'Deutsch', 'fr': 'Français', 'es': 'Español'}

_catalog = {}
_lang = SOURCE_LANG


def available():
    langs = {SOURCE_LANG} | {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(LOCALES_DIR, '*.json'))}
    return sorted(langs)


def _system_lang():
    for var in ('LANGUAGE', 'LC_ALL', 'LC_MESSAGES', 'LANG'):
        v = os.environ.get(var)
        if v: return v.split(':')[0].split('.')[0].split('_')[0].lower()
    try:
        return (locale.getlocale()[0] or '').split('_')[0].lower()
    except ValueError:
        return ''


def saved_lang():
    try:
        return json.load(open(SETTINGS)).get('lang')
    except (OSError, ValueError):
        return None


def save_lang(code):
    os.makedirs(DATA_DIR, exist_ok=True)
    try: data = json.load(open(SETTINGS))
    except (OSError, ValueError): data = {}
    data['lang'] = code
    json.dump(data, open(SETTINGS, 'w'), indent=1)


def set_lang(code):
    global _lang, _catalog
    code = code if code in available() else ('en' if 'en' in available() else SOURCE_LANG)
    _lang = code
    _catalog = {}
    if code != SOURCE_LANG:
        with open(os.path.join(LOCALES_DIR, f'{code}.json'), encoding='utf-8') as f:
            _catalog = json.load(f)


def current():
    return _lang


def _(text):
    return _catalog.get(text, text)


def init():
    pref = os.environ.get('BIOS_INSPECTOR_LANG') or saved_lang() or _system_lang() or SOURCE_LANG
    set_lang(pref if pref in available() else ('en' if pref != SOURCE_LANG else SOURCE_LANG))


init()
