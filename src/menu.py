"""Albero dei menu del setup, ricostruito dai FormSet/Form/Ref dell'IFR.

Ogni pagina (form) contiene le voci nell'ordine del BIOS: titoli di sezione, testi,
opzioni e collegamenti (Ref) ad altre pagine, anche di altri moduli.
"""


class Menu:
    def __init__(self, formsets):
        self.formsets = {}          # chiave -> formset
        by_guid = {}
        for i, fs in enumerate(formsets):
            key = f"{fs['module']}#{i}"
            fs['key'] = key
            self.formsets[key] = fs
            by_guid.setdefault(fs['guid'], []).append(fs)
        # uno stesso GUID può comparire in più file (varianti CPU): vince quello con più valori letti
        self.by_guid = {g: max(lst, key=_valued)['key'] for g, lst in by_guid.items()}
        self.root = self._find_root()
        self.reachable = self._reachable()

    # -- navigazione ------------------------------------------------------------
    def page(self, ref):
        """ref = (chiave formset, id form) -> dict(title, entries, formset) o None."""
        fs = self.formsets.get(ref[0]) if ref else None
        if not fs: return None
        form = fs['forms'].get(ref[1])
        return dict(form, formset=fs) if form else None

    def target(self, fs_key, entry):
        """Destinazione di una voce Ref vista dal formset fs_key."""
        key = self.by_guid.get(entry['formset']) if entry.get('formset') else fs_key
        if key is None: return None
        fs = self.formsets[key]
        fid = entry['form']
        if fid not in fs['forms']:
            if not fs['order']: return None
            fid = fs['order'][0]       # Ref a un altro formset senza form specifica: prima pagina
        return (key, fid)

    def tabs(self):
        """Schede principali: le voci Ref della pagina radice."""
        root = self.page(self.root)
        if not root: return []
        return [(e, self.target(self.root[0], e)) for e in root['entries'] if e['type'] == 'ref']

    def orphans(self):
        """Formset non raggiungibili dalla radice (menu dinamici, pagine nascoste)."""
        out = []
        for key, fs in self.formsets.items():
            if key in self.reachable or not fs['order'] or self.by_guid.get(fs['guid']) != key: continue
            if not any(e['type'] in ('q', 'ref') for f in fs['forms'].values() for e in f['entries']): continue
            out.append((key, fs['order'][0]))
        return sorted(out, key=lambda r: self.formsets[r[0]]['title'].lower())

    # -- interni ---------------------------------------------------------------------
    def _find_root(self):
        cands = [fs for fs in self.formsets.values() if fs['order']]
        if not cands: return None
        def score(fs):
            refs = sum(e['type'] == 'ref' for e in fs['forms'][fs['order'][0]]['entries'])
            return (fs['title'].lower() == 'setup', fs['module'].lower() == 'setup', refs, len(fs['forms']))
        best = max(cands, key=score)
        return (best['key'], best['order'][0])

    def _reachable(self):
        """Visita in ampiezza dalla radice: registra il percorso (genitore) di ogni pagina
        e in quale pagina compare ogni opzione."""
        self.parent, self.where = {}, {}
        if not self.root: return set()
        seen, queue = {self.root}, [self.root]
        while queue:
            ref = queue.pop(0)
            p = self.page(ref)
            if not p: continue
            for e in p['entries']:
                if e['type'] == 'q':
                    self.where.setdefault(_ikey(e['item']), ref)
                elif e['type'] == 'ref':
                    t = self.target(ref[0], e)
                    if t and t not in seen:
                        seen.add(t); self.parent[t] = (ref, e['name']); queue.append(t)
        # opzioni in pagine non raggiungibili: indicizzate comunque
        for key, fs in self.formsets.items():
            for fid, f in fs['forms'].items():
                for e in f['entries']:
                    if e['type'] == 'q': self.where.setdefault(_ikey(e['item']), (key, fid))
        return {r[0] for r in seen}

    def path(self, ref):
        """Percorso dalla radice: [(etichetta, ref), ...] fino a ref incluso."""
        out = []
        while ref in self.parent:
            prev, name = self.parent[ref]
            out.append((name, ref)); ref = prev
        if ref != self.root:   # pagina fuori dall'albero principale
            p = self.page(ref)
            out.append(((p['formset']['title'] if p else '?'), ref))
        return list(reversed(out))

    def locate(self, item):
        """Pagina in cui compare un'opzione (dict item), o None."""
        return self.where.get(_ikey(item))


def _ikey(it):
    # stessa opzione anche se definita in più file (varianti): variabile + offset + nome
    return (it['var'], it['guid'], it['off'], it['name'])


def _valued(fs):
    return sum(1 for f in fs['forms'].values() for e in f['entries']
               if e['type'] == 'q' and e['item'].get('value') is not None)


def build_menu(formsets):
    return Menu(formsets)
