"""Parser dell'output di IFRExtractor: opzioni (variabile/offset/valori) e struttura dei menu."""
import glob, os, re

from .paths import IFR_DIR

RX_VARSTORE = re.compile(r'VarStore(?:Efi)? Guid: ([0-9A-F-]+), VarStoreId: (0x[0-9A-F]+),.*?Name: "([^"]*)"')
RX_FORM = re.compile(r'^\s*Form FormId: (0x[0-9A-F]+), Title: "([^"]*)"')
RX_Q = re.compile(r'^(\s*)(OneOf|Numeric|CheckBox) Prompt: "([^"]*)", Help: "(.*?)", QuestionFlags: (0x[0-9A-F]+), QuestionId: (0x[0-9A-F]+), VarStoreId: (0x[0-9A-F]+), VarOffset: (0x[0-9A-F]+)(.*)$')
RX_OPT = re.compile(r'OneOfOption Option: "([^"]*)" Value: (\d+)(, Default)?')
RX_DEF = re.compile(r'^\s*Default DefaultId: 0x0 Value: (\d+)')
RX_COND = re.compile(r'^(\s*)(SuppressIf|GrayOutIf|DisableIf)\b')


def strip(line):
    line = re.sub(r'^0x[0-9A-F]+: ', '', line.rstrip('\n'))
    return re.sub(r' \{ [0-9A-F ]+\}$', '', line)


def indent(s):
    return len(s) - len(s.lstrip('\t'))


RX_FORMSET = re.compile(r'^\s*FormSet Guid: ([0-9A-F-]+), Title: "([^"]*)"')
RX_REF = re.compile(r'^\s*Ref Prompt: "([^"]*)", Help: "(.*?)", QuestionFlags.*?FormId: (0x[0-9A-F]+)(?:, RefQuestionId: 0x[0-9A-F]+, FormSetGuid: ([0-9A-F-]+))?')
RX_SUB = re.compile(r'^\s*Subtitle Prompt: "([^"]*)"')
RX_TEXT = re.compile(r'^\s*Text Prompt: "([^"]*)", Help: "(.*?)", Text: "([^"]*)"')
RX_MISC = re.compile(r'^\s*(Date|Time|Password|String|Action|ResetButton) Prompt: "([^"]*)", Help: "(.*?)"')


def parse_ifr(path, module):
    """Restituisce (items, formsets).
    items: opzioni con variabile/offset. formsets: struttura del menu
    {guid, title, module, forms: {formid: {title, entries}}} con le voci in ordine."""
    stores, items, form, cur, conds = {}, [], '', None, []
    formsets, fs, fobj = [], None, None

    def add(entry):
        entry['conds'] = sorted({c[1] for c in conds})
        if fobj is not None: fobj['entries'].append(entry)

    for raw in open(path, encoding='utf-8', errors='replace'):
        line = strip(raw)
        ind = indent(line)
        conds = [c for c in conds if c[0] < ind]
        m = RX_VARSTORE.search(line)
        if m:
            stores[int(m.group(2), 16)] = (m.group(3), m.group(1).lower())
            continue
        m = RX_FORMSET.match(line)
        if m:
            fs = dict(guid=m.group(1).upper(), title=m.group(2), module=module, forms={}, order=[])
            formsets.append(fs); continue
        m = RX_FORM.match(line)
        if m:
            form = m.group(2)
            fid = int(m.group(1), 16)
            fobj = dict(id=fid, title=form, entries=[])
            if fs is not None and fid not in fs['forms']:
                fs['forms'][fid] = fobj; fs['order'].append(fid)
            continue
        m = RX_COND.match(line)
        if m:
            conds.append((ind, m.group(2))); continue
        m = RX_Q.match(line)
        if m:
            kind, rest = m.group(2), m.group(9)
            size = 1
            sm = re.search(r'Size: (\d+)', rest)
            if sm: size = int(sm.group(1)) // 8
            mn = re.search(r'Min: (0x[0-9A-F]+), Max: (0x[0-9A-F]+)', rest)
            cur = dict(module=module, form=form, kind=kind, name=m.group(3), help=m.group(4),
                       qflags=int(m.group(5), 16), vsid=int(m.group(7), 16), off=int(m.group(8), 16),
                       size=size, opts=[], default=None,
                       min=int(mn.group(1), 16) if mn else None, max=int(mn.group(2), 16) if mn else None,
                       conds=sorted({c[1] for c in conds}))
            if kind == 'CheckBox':
                cur['opts'] = [['Disabled', 0], ['Enabled', 1]]
                cur['default'] = 1 if 'Default: Enabled' in rest else 0
            items.append(cur); add(dict(type='q', item=cur)); continue
        m = RX_REF.match(line)
        if m:
            add(dict(type='ref', name=m.group(1), help=m.group(2), form=int(m.group(3), 16),
                     formset=(m.group(4) or '').upper() or None)); continue
        m = RX_SUB.match(line)
        if m:
            add(dict(type='sub', name=m.group(1))); continue
        m = RX_TEXT.match(line)
        if m:
            add(dict(type='text', name=m.group(1), help=m.group(2), text=m.group(3))); continue
        m = RX_MISC.match(line)
        if m:
            add(dict(type='misc', kind=m.group(1), name=m.group(2), help=m.group(3))); continue
        if cur is not None:
            m = RX_OPT.search(line)
            if m:
                cur['opts'].append([m.group(1), int(m.group(2))])
                if m.group(3): cur['default'] = int(m.group(2))
                continue
            m = RX_DEF.match(line)
            if m and cur['default'] is None:
                cur['default'] = int(m.group(1))
    for it in items:
        st = stores.get(it['vsid'])
        it['var'], it['guid'] = st if st else (None, None)
        it.pop('vsid')
    return items, formsets


RX_PAIR = re.compile(r'(OneOf|Numeric|CheckBox) Prompt: "([^"]*)", Help: "(.*?)", QuestionFlags')


def pair_score(path):
    """Quanto e' plausibile l'abbinamento form package / string package di un file IFR."""
    score = 0
    for m in RX_PAIR.finditer(open(path, encoding='utf-8', errors='replace').read()):
        prompt, hlp = m.group(2), m.group(3)
        if prompt == 'InvalidId' or hlp == 'InvalidId': score -= 3
        elif len(prompt) <= 50 and not prompt.endswith('.') and (len(hlp) >= len(prompt) or hlp == 'No help string'): score += 1
        else: score -= 1
    return score


def pick_ifr_files(ifr_dir):
    """IFRExtractor genera un file per ogni coppia form package (N) x string package (M):
    per ogni modulo e N tiene solo l'M con le stringhe coerenti."""
    groups = {}
    for f in glob.glob(os.path.join(ifr_dir, '*.ifr.txt')):
        m = re.match(r'(.+)__body\.bin\.(\d+)\.(\d+)\.', os.path.basename(f))
        if m: groups.setdefault((m.group(1), m.group(2)), []).append(f)
    best = []
    for files in groups.values():
        scored = sorted(((pair_score(f), f) for f in files), reverse=True)
        if scored[0][0] > 0: best.append(scored[0][1])
    return sorted(best)


def has_ifr(ifr_dir=IFR_DIR):
    return bool(glob.glob(os.path.join(ifr_dir, '*.ifr.txt')))
