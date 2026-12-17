"""Vista "BIOS": naviga il setup come nell'interfaccia reale (schede, sottomenu, ordine delle voci)
con il valore attuale accanto a ogni opzione e il pannello di aiuto a destra."""
from gi.repository import Adw, Gtk, GLib, Pango

from model import label
from gui import guide
import knowledge
from i18n import _

ORPHANS = ('__orphans__', 0)   # pagina virtuale "Altri menu"


class BiosView(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=['bios-view'])
        self.win, self.menu, self.ref, self.history = win, None, None, []
        self.fs_other = {}

        # schede
        # schede: vanno a capo su più righe invece di scorrere (niente barra sopra i nomi)
        self.tabs = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False, hexpand=True,
                                max_children_per_line=40, min_children_per_line=1,
                                column_spacing=4, row_spacing=4, valign=Gtk.Align.START)
        self.t_hidden = Gtk.ToggleButton(label=_('Mostra nascoste'), css_classes=['flat'],
                                         tooltip_text=_('Mostra anche le voci con SuppressIf (non visibili nel menu reale in condizioni normali)'))
        self.t_other = Gtk.ToggleButton(label=_('Solo questa CPU'), active=True, css_classes=['flat'],
                                        tooltip_text=_('Nasconde i menu AMD pensati per altre famiglie di CPU'))
        for t in (self.t_hidden, self.t_other): t.connect('toggled', lambda *_: self._render())
        bar = Gtk.Box(spacing=6, css_classes=['bios-tabs'])
        bar.append(self.tabs)   # le schede hanno la riga tutta per sé (evita cicli di layout con il wrap)

        # percorso
        self.back = Gtk.Button(icon_name='go-previous-symbolic', css_classes=['flat'], tooltip_text=_('Indietro (Esc)'))
        self.back.connect('clicked', lambda *_: self.go_back())
        self.crumbs = Gtk.Box(spacing=0)
        cbar = Gtk.Box(spacing=6, css_classes=['bios-crumbs'])
        filters = Gtk.Box(css_classes=['linked', 'bios-filters'], valign=Gtk.Align.CENTER, halign=Gtk.Align.END, hexpand=True)
        filters.append(self.t_other); filters.append(self.t_hidden)
        cbar.append(self.back); cbar.append(self.crumbs); cbar.append(filters)

        # voci + aiuto
        self.list = Gtk.ListBox(css_classes=['bios-list'], selection_mode=Gtk.SelectionMode.SINGLE,
                                activate_on_single_click=False)
        self.list.connect('row-selected', self._on_selected)
        self.list.connect('row-activated', self._on_activated)
        self.list_sc = Gtk.ScrolledWindow(child=self.list, vexpand=True, hexpand=True)

        self.h_title = Gtk.Label(xalign=0, wrap=True, css_classes=['title'], selectable=True)
        self.h_help = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.h_opts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.h_loc = Gtk.Label(xalign=0, wrap=True, selectable=True, css_classes=['loc'])
        hbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.h_guide = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w in (self.h_title, self.h_help, self.h_guide, self.h_opts, self.h_loc): hbox.append(w)
        help_sc = Gtk.ScrolledWindow(child=hbox, css_classes=['bios-help'], hscrollbar_policy=Gtk.PolicyType.NEVER)
        help_sc.set_size_request(340, -1)

        body = Gtk.Paned(start_child=self.list_sc, end_child=help_sc, resize_end_child=False,
                         shrink_end_child=False, vexpand=True)
        body.connect('realize', lambda p: GLib.idle_add(lambda: p.set_position(max(400, p.get_width() - 360)) and False))

        self.append(bar); self.append(cbar); self.append(body)

        esc = Gtk.EventControllerKey(); esc.connect('key-pressed', self._on_key); self.add_controller(esc)

    # ---- dati ---------------------------------------------------------------------------
    def set_data(self, meta, rows, menu):
        self.menu = menu
        self.t_other.set_visible(any(r['other'] for r in rows))
        # un formset è "di un'altra CPU" se tutte le sue opzioni lo sono
        self.fs_other = {}
        for key, fs in menu.formsets.items():
            qs = [e['item'] for f in fs['forms'].values() for e in f['entries'] if e['type'] == 'q']
            self.fs_other[key] = bool(qs) and all(q.get('other') for q in qs)
        self.tabs.remove_all()
        self.tab_buttons, group = [], None
        for e, target in menu.tabs() + [(dict(name=_('Altri menu'), conds=[]), ORPHANS)]:
            if not target: continue
            b = Gtk.ToggleButton(label=e['name'], css_classes=['flat'], group=group)
            group = group or b
            b.target = target
            b.connect('clicked', lambda b: b.get_active() and self.open(b.target, reset=True))
            self.tabs.append(b); self.tab_buttons.append(b)
        keep = self.ref if self.ref and (self.ref == ORPHANS or menu.page(self.ref)) else None
        if keep: self.open(keep, push=False)
        elif self.tab_buttons: self.tab_buttons[0].set_active(True); self.open(self.tab_buttons[0].target, reset=True)

    # ---- navigazione ------------------------------------------------------------------------
    def open(self, ref, push=True, reset=False, select_item=None):
        if reset: self.history = []
        elif push and self.ref and ref != self.ref: self.history.append(self.ref)
        self.ref = ref
        self._sync_tab()
        self._render(select_item)

    def go_back(self):
        if self.history: self.open(self.history.pop(), push=False)

    def show_item(self, item):
        ref = self.menu.locate(item) if self.menu else None
        if not ref: return False
        if item.get('conds') and not self.t_hidden.get_active(): self.t_hidden.set_active(True)
        if item.get('other') and self.t_other.get_active(): self.t_other.set_active(False)
        self.history = [r for _, r in self.menu.path(ref)[:-1]]
        self.open(ref, push=False, select_item=item)
        return True

    def _sync_tab(self):
        path = [r for _, r in self.menu.path(self.ref)] if self.ref != ORPHANS else [ORPHANS]
        top = path[0] if path else None
        match = next((b for b in self.tab_buttons if b.target == top), None)
        if match is None and self.tab_buttons and self.ref != self.menu.root:
            match = self.tab_buttons[-1]          # pagina fuori dall'albero: scheda "Altri menu"
        if match is not None and not match.get_active():
            match.set_active(True)

    def _on_key(self, _c, keyval, _code, _state):
        from gi.repository import Gdk
        if keyval in (Gdk.KEY_Escape, Gdk.KEY_BackSpace) and self.history:
            self.go_back(); return True
        return False

    # ---- disegno della pagina -------------------------------------------------------------------
    def _entries(self):
        if self.ref == ORPHANS:
            return [dict(type='sub', name=_('Menu non collegati alla pagina principale'), conds=[])] + [
                dict(type='ref', name=self.menu.formsets[k]['title'] or k, help=_('Modulo {m}').format(m=self.menu.formsets[k]['module']),
                     conds=[], _target=(k, fid), _other=self.fs_other.get(k))
                for k, fid in self.menu.orphans()]
        p = self.menu.page(self.ref)
        return p['entries'] if p else []

    def _render(self, select_item=None):
        if not self.menu or not self.ref: return
        show_hidden, only_cpu = self.t_hidden.get_active(), self.t_other.get_active()
        # percorso
        while (c := self.crumbs.get_first_child()): self.crumbs.remove(c)
        path = self.menu.path(self.ref) if self.ref != ORPHANS else [(_('Altri menu'), ORPHANS)]
        for i, (name, ref) in enumerate(path):
            if i: self.crumbs.append(Gtk.Label(label='›', css_classes=['sep']))
            b = Gtk.Button(label=name, css_classes=['flat'])
            b.connect('clicked', lambda _b, r=ref: self._jump(r))
            self.crumbs.append(b)
        self.back.set_sensitive(bool(self.history))

        while (c := self.list.get_first_child()): self.list.remove(c)
        fs_key = self.ref[0]
        to_select = None
        for e in self._entries():
            hidden = 'SuppressIf' in e['conds'] or 'DisableIf' in e['conds']
            if hidden and not show_hidden: continue
            target = None
            if e['type'] == 'ref':
                target = e.get('_target') or self.menu.target(fs_key, e)
                if only_cpu and (e.get('_other') or (target and self.fs_other.get(target[0]))): continue
            if e['type'] == 'q' and only_cpu and e['item'].get('other'): continue
            row = self._row(e, target, hidden)
            if row is None: continue
            self.list.append(row)
            if select_item is not None and e['type'] == 'q' and e['item'] is select_item: to_select = row
        first = to_select or next((r for r in self._rows() if r.get_selectable()), None)
        if first:
            self.list.select_row(first)
            if to_select: self._scroll_when_ready(to_select)
        else:
            self._help(None)
        if not to_select: self.list.grab_focus()

    def _rows(self):
        c = self.list.get_first_child()
        while c: yield c; c = c.get_next_sibling()

    def _scroll_when_ready(self, row):
        """Scorre fino alla riga quando la lista è visibile e la sua disposizione è stabile.
        Si controlla a ogni fotogramma (tick callback), non con un numero fisso di tentativi:
        al primo "Mostra nel BIOS" la vista è appena comparsa e le righe non hanno ancora posizione."""
        self._pending, self._last_layout, self._stable, self._frames, self._settle_until = row, None, 0, 0, 0
        if not getattr(self, '_ticking', False):
            self._ticking = True
            self.list.add_tick_callback(self._scroll_tick)

    def _scroll_tick(self, _widget, _clock):
        row = self._pending
        self._frames += 1
        if row is None or row.get_parent() is not self.list or self._frames > 600:   # ~10 s: rinuncia
            self._ticking = False; return GLib.SOURCE_REMOVE
        adj = self.list_sc.get_vadjustment()
        ok, rect = row.compute_bounds(self.list)
        if not self.list.get_mapped() or not ok or rect.get_height() <= 0 or adj.get_page_size() <= 0:
            return GLib.SOURCE_CONTINUE
        layout = (round(rect.get_y()), round(adj.get_upper()), round(adj.get_page_size()))
        self._stable = self._stable + 1 if layout == self._last_layout else 0
        self._last_layout = layout
        if self._stable < 2:                       # aspetta 3 fotogrammi uguali
            return GLib.SOURCE_CONTINUE
        target = rect.get_y() - (adj.get_page_size() - rect.get_height()) / 2
        target = max(adj.get_lower(), min(target, adj.get_upper() - adj.get_page_size()))
        if abs(adj.get_value() - target) > 1:
            adj.set_value(target)
        if not row.has_css_class('bios-found'):     # primo posizionamento: focus ed evidenziazione
            row.grab_focus()
            row.add_css_class('bios-found')
            GLib.timeout_add(2500, lambda: row.remove_css_class('bios-found') or False)
            self._settle_until = self._frames + 60  # per ~1 s ricentra se la disposizione cambia ancora
        if self._frames < self._settle_until:
            self._stable = 2                        # resta attivo e ricalcola al prossimo fotogramma
            return GLib.SOURCE_CONTINUE
        self._pending, self._ticking = None, False
        return GLib.SOURCE_REMOVE

    def _jump(self, ref):
        path = [r for _, r in self.menu.path(ref)] if ref != ORPHANS else []
        self.history = path[:-1]
        self.open(ref, push=False)

    def _row(self, e, target, hidden):
        t = e['type']
        box = Gtk.Box(spacing=12)
        prompt = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END, css_classes=['bios-prompt'])
        value = Gtk.Label(xalign=1, css_classes=['bios-value'])
        box.append(prompt)
        selectable = True
        if t == 'sub':
            if not e['name'].strip(): return Gtk.ListBoxRow(child=Gtk.Box(height_request=6), selectable=False, activatable=False)
            prompt.set_text(e['name']); prompt.set_css_classes(['bios-sub']); selectable = False
        elif t == 'ref':
            prompt.set_text(f"▸ {e['name']}"); prompt.set_css_classes(['bios-ref'])
            if not target: prompt.add_css_class('bios-gray')
        elif t == 'text':
            if not e['name'].strip(): return None      # testo senza etichetta: nel BIOS reale non si vede
            prompt.set_text(e['name']); value.set_text(e['text'] if e['text'] not in ('N/A', '') else _('(dinamico)'))
            value.set_css_classes(['bios-text']); box.append(value)
        elif t == 'misc':
            prompt.set_text(e['name']); value.set_text(f"[{e['kind']}]"); value.set_css_classes(['bios-text']); box.append(value)
        else:
            it = e['item']
            prompt.set_text(it['name'])
            cur = label(it, it['value'])
            value.set_text(f'[{cur}]' if cur is not None else _('[n/d]'))
            if knowledge.lookup(it['name']):
                box.append(Gtk.Label(label='💡', tooltip_text=_('Spiegata nella guida (pannello a destra)')))
            if it.get('changed'): value.add_css_class('changed')
            if cur is None: value.add_css_class('bios-gray')
            box.append(value)
        if hidden:
            box.add_css_class('bios-hidden')
            box.append(Gtk.Label(label=_('nascosta'), css_classes=['bios-tag']))
        elif 'GrayOutIf' in e['conds']:
            box.add_css_class('bios-gray')
        row = Gtk.ListBoxRow(child=box, selectable=selectable, activatable=(t == 'ref' and target is not None))
        row.entry, row.target = e, target
        return row

    # ---- interazione --------------------------------------------------------------------------
    def _on_activated(self, _lb, row):
        if getattr(row, 'target', None): self.open(row.target)

    def _on_selected(self, _lb, row):
        self._help(getattr(row, 'entry', None) if row else None, getattr(row, 'target', None) if row else None)

    def _help(self, e, target=None):
        while (c := self.h_opts.get_first_child()): self.h_opts.remove(c)
        while (c := self.h_guide.get_first_child()): self.h_guide.remove(c)
        if e and e['type'] == 'q':
            g = guide.build(e['item'], label(e['item'], e['item']['value']), dark=True)
            if g: self.h_guide.append(g)
        if not e:
            for w in (self.h_title, self.h_help, self.h_loc): w.set_text('')
            return
        name = e['item']['name'] if e['type'] == 'q' else e.get('name', '')
        hlp = e['item']['help'] if e['type'] == 'q' else e.get('help', '')
        self.h_title.set_text(name)
        self.h_help.set_text('' if hlp in ('No help string', '') else hlp)
        loc = ''
        if e['type'] == 'q':
            it = e['item']
            if it['kind'] == 'Numeric':
                self.h_opts.append(Gtk.Label(xalign=0, css_classes=['opt'],
                                             label=_('Intervallo: {a} – {b}   Default: {d}').format(a=it['min'], b=it['max'], d=label(it, it['default']))))
            for oname, val in it['opts']:
                mark = '●' if val == it['value'] else '○'
                star = '  (' + _('default') + ')' if val == it['default'] else ''
                self.h_opts.append(Gtk.Label(xalign=0, label=f'{mark} {oname}{star}',
                                             css_classes=['opt'] + (['current'] if val == it['value'] else [])))
            loc = _('{v} @ 0x{o:X} ({s} B)\nmodulo {m}').format(v=it['var'], o=it['off'], s=it['size'], m=it['module'])
            if it.get('changed'): loc = _('Modificato rispetto al default') + '\n' + loc
        elif e['type'] == 'ref':
            loc = _('Invio / doppio clic per aprire') if target else _('Pagina non disponibile nel firmware estratto')
        if e['conds']: loc += ('\n' if loc else '') + _('Condizione: {c}').format(c=', '.join(e['conds']))
        self.h_loc.set_text(loc)
