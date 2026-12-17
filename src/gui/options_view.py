"""Vista "Elenco": tutte le opzioni in tabella, con ricerca, filtri e dettaglio."""
from gi.repository import Adw, Gtk, Gio, GObject, Pango

from model import label
import knowledge
from gui import guide
from i18n import _


class Row(GObject.Object):
    def __init__(self, d):
        super().__init__()
        self.d = d
        self.page = f"{d['module']} › {d['form']}"
        self.cur = label(d, d['value'])
        self.dflt = label(d, d['default'])
        if d['kind'] == 'Numeric':
            self.opts = _('intervallo {a}–{b}').format(a=d['min'], b=d['max']) if d['min'] is not None else ''
        else:
            self.opts = ' · '.join(o[0] for o in d['opts'])
        self.loc = f"{d['var'] or '?'} @0x{d['off']:X}" + (f" [{d['size']}B]" if d['size'] > 1 else '')
        self.hidden = bool(d['conds'])
        self.guide = knowledge.lookup(d['name'])
        gtxt = knowledge.text(self.guide)['summary'] if self.guide else ''   # solo il riassunto: la ricerca resta mirata
        self.search = ' '.join(str(x) for x in (d['name'], d['help'], self.page, d['var'], self.cur, gtxt)).lower()


def make_column(title, getter, css=None, expand=False, width=-1):
    f = Gtk.SignalListItemFactory()

    def setup(_f, item):
        item.set_child(Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END))

    def bind(_f, item):
        r, lbl = item.get_item(), item.get_child()
        text = getter(r)
        lbl.set_text(text or '—'); lbl.set_tooltip_text(text or None)
        for c in ('changed', 'dim', 'mono', 'cond'): lbl.remove_css_class(c)
        for c in (css(r) if css else []): lbl.add_css_class(c)

    f.connect('setup', setup); f.connect('bind', bind)
    col = Gtk.ColumnViewColumn(title=title, factory=f, resizable=True, expand=expand, fixed_width=width)
    key = lambda r: (getter(r) or '').lower()
    col.set_sorter(Gtk.CustomSorter.new(lambda a, b, _: (key(a) > key(b)) - (key(a) < key(b)), None))
    return col


class OptionsView(Gtk.Paned):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, position=250, shrink_start_child=False)
        self.win, self.module = win, None

        # modello
        self.store = Gio.ListStore(item_type=Row)
        self.filter = Gtk.CustomFilter.new(self._match, None)
        self.filtered = Gtk.FilterListModel(model=self.store, filter=self.filter)
        self.cv = Gtk.ColumnView(show_row_separators=True, reorderable=True)
        self.sel = Gtk.SingleSelection(model=Gtk.SortListModel(model=self.filtered, sorter=self.cv.get_sorter()),
                                       autoselect=False, can_unselect=True)
        self.sel.connect('notify::selected-item', self._on_select)
        self.cv.set_model(self.sel)
        self.cv.append_column(make_column(_('Opzione'), lambda r: ('💡 ' if r.guide else '') + r.d['name'].strip(), expand=True, width=360))
        self.cv.append_column(make_column(
            _('Valore attuale'), lambda r: r.cur if r.cur is not None else (_('n/d') if r.d['present'] else _('variabile assente')),
            css=lambda r: ['changed'] if r.d['changed'] else (['dim'] if r.cur is None else []), width=170))
        self.cv.append_column(make_column(_('Default'), lambda r: r.dflt, width=150))
        self.cv.append_column(make_column(_('Opzioni'), lambda r: r.opts, css=lambda r: ['dim'], width=220))
        self.cv.append_column(make_column(_('Visibilità'), lambda r: '/'.join(r.d['conds']),
                                          css=lambda r: ['cond'] if r.hidden else [], width=100))
        self.cv.append_column(make_column(_('Pagina'), lambda r: r.page, css=lambda r: ['dim'], width=240))
        self.cv.append_column(make_column(_('Variabile'), lambda r: r.loc, css=lambda r: ['mono'], width=220))

        # barra filtri
        self.search = Gtk.SearchEntry(placeholder_text=_('Cerca opzione, aiuto, valore, variabile…'), hexpand=True)
        self.search.connect('search-changed', lambda *_: self.refilter())
        self.t_chg = Gtk.ToggleButton(label=_('Modificate'))
        self.t_hid = Gtk.ToggleButton(label=_('Condizionali'))
        self.t_val = Gtk.ToggleButton(label=_('Con valore'), active=True)
        self.t_gd = Gtk.ToggleButton(label=_('Con guida'), tooltip_text=_('Solo le opzioni spiegate nella guida integrata'))
        self.t_oth = Gtk.ToggleButton(label=_('Solo questa CPU'), active=True,
                                      tooltip_text=_('Nasconde i menu AMD pensati per altre famiglie di CPU'))
        box = Gtk.Box(css_classes=['linked'])
        for t in (self.t_chg, self.t_gd, self.t_hid, self.t_val, self.t_oth):
            t.connect('toggled', lambda *_: self.refilter()); box.append(t)
        self.count = Gtk.Label(css_classes=['dim-label', 'numeric'])
        fbar = Gtk.Box(spacing=8, margin_start=12, margin_end=12, margin_top=8, margin_bottom=8)
        fbar.append(self.search); fbar.append(box); fbar.append(self.count)

        # dettaglio
        self.d_title = Gtk.Label(xalign=0, wrap=True, css_classes=['detail-title'], selectable=True, hexpand=True)
        self.d_goto = Gtk.Button(child=Adw.ButtonContent(label=_('Mostra nel BIOS'), icon_name='go-jump-symbolic'), css_classes=['pill'],
                                 tooltip_text=_('Apri la pagina del menu in cui si trova questa opzione'))
        self.d_goto.connect('clicked', lambda *_: self.win.show_in_bios(self.sel.get_selected_item().d))
        head = Gtk.Box(spacing=12); head.append(self.d_title); head.append(self.d_goto)
        self.d_path = Gtk.Label(xalign=0, wrap=True, selectable=True, css_classes=['accent'])
        self.d_help = Gtk.Label(xalign=0, wrap=True, selectable=True, css_classes=['dim-label'])
        self.d_opts = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12,
                                  row_spacing=4, column_spacing=4)
        self.d_info = Gtk.Label(xalign=0, wrap=True, selectable=True, css_classes=['mono'])
        dbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=16, margin_end=16,
                       margin_top=12, margin_bottom=12)
        self.d_guide = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for w in (head, self.d_path, self.d_help, self.d_guide, self.d_opts, self.d_info): dbox.append(w)
        self.detail = Gtk.ScrolledWindow(child=dbox, min_content_height=280, visible=False)

        paned = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL, start_child=Gtk.ScrolledWindow(child=self.cv, vexpand=True),
                          end_child=self.detail, resize_end_child=False, shrink_end_child=False, position=480)
        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        content.append(fbar); content.append(Gtk.Separator()); content.append(paned)

        # sidebar moduli
        self.mod_list = Gtk.ListBox(css_classes=['navigation-sidebar'])
        self.mod_list.connect('row-selected', self._on_module)
        self.stats = Gtk.Label(xalign=0, wrap=True, css_classes=['dim-label', 'caption'],
                               margin_start=12, margin_end=12, margin_bottom=12, margin_top=6)
        side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        side.append(Gtk.ScrolledWindow(child=self.mod_list, vexpand=True)); side.append(self.stats)

        self.set_start_child(side); self.set_end_child(content)

    # ---- dati ----------------------------------------------------------------------
    def set_data(self, meta, rows, menu):
        self.menu = menu
        self.t_oth.set_visible(any(r['other'] for r in rows))
        self.store.splice(0, self.store.get_n_items(), [Row(d) for d in rows])
        counts = {}
        for r in rows: counts[r['module']] = counts.get(r['module'], 0) + 1
        while (c := self.mod_list.get_first_child()): self.mod_list.remove(c)
        for name in [None] + sorted(counts):
            box = Gtk.Box(spacing=6, margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
            box.append(Gtk.Label(label=name or _('Tutti i moduli'), xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END))
            box.append(Gtk.Label(label=str(counts[name] if name else len(rows)), css_classes=['dim-label', 'numeric']))
            row = Gtk.ListBoxRow(child=box); row.module = name
            self.mod_list.append(row)
        self.mod_list.select_row(self.mod_list.get_row_at_index(0))
        val = sum(r['value'] is not None for r in rows); chg = sum(r['changed'] for r in rows)
        self.stats.set_text(_('{n} opzioni nel firmware\n{v} con valore letto\n{c} diverse dal default\nletto alle {t}')
                            .format(n=len(rows), v=val, c=chg, t=meta['generated'][-5:]))
        self.refilter()

    # ---- filtri -------------------------------------------------------------------------
    def _match(self, r, _data):
        if self.module and r.d['module'] != self.module: return False
        if self.t_chg.get_active() and not r.d['changed']: return False
        if self.t_hid.get_active() and not r.hidden: return False
        if self.t_gd.get_active() and not r.guide: return False
        if self.t_val.get_active() and r.cur is None: return False
        if self.t_oth.get_active() and r.d['other'] and not self.module: return False
        q = self.search.get_text().strip().lower()
        return not q or q in r.search

    def refilter(self):
        self.filter.changed(Gtk.FilterChange.DIFFERENT)
        self.count.set_text(_('{n} risultati').format(n=self.filtered.get_n_items()))

    def _on_module(self, _lb, row):
        self.module = row.module if row else None; self.refilter()

    def _on_select(self, *_a):
        r = self.sel.get_selected_item()
        self.detail.set_visible(r is not None)
        if not r: return
        d = r.d
        self.d_title.set_text(d['name'])
        ref = self.menu.locate(d)
        self.d_path.set_text(' › '.join(n for n, _ in self.menu.path(ref)) if ref else '')
        self.d_goto.set_sensitive(ref is not None)
        self.d_help.set_text('' if d['help'] == 'No help string' else d['help'])
        while (c := self.d_guide.get_first_child()): self.d_guide.remove(c)
        g = guide.build(d, r.cur)
        if g: self.d_guide.append(g)
        while (c := self.d_opts.get_first_child()): self.d_opts.remove(c)
        if d['kind'] != 'Numeric':
            for name, val in d['opts']:
                lbl = Gtk.Label(label=name + (' ★' if val == d['default'] else ''),
                                css_classes=['card'] + (['opt-current'] if val == d['value'] else []),
                                margin_start=2, margin_end=2, margin_top=2, margin_bottom=2)
                lbl.set_tooltip_text(_('valore {v}').format(v=val) + (' · ' + _('default') if val == d['default'] else '')
                                     + (' · ' + _('attuale') if val == d['value'] else ''))
                self.d_opts.append(lbl)
        self.d_opts.set_visible(d['kind'] != 'Numeric')
        self.d_info.set_text(
            _('Valore attuale: {cur}   ·   Default: {d}   ·   Tipo: {k}').format(
                cur=r.cur if r.cur is not None else _('n/d'), d=r.dflt or '—', k=d['kind'])
            + (_('   ·   Intervallo: {a}–{b}').format(a=d['min'], b=d['max']) if d['kind'] == 'Numeric' else '') + '\n'
            + _('Variabile: {v}-{g}  offset 0x{o:X}  ({s} byte)').format(v=d['var'], g=d['guid'], o=d['off'], s=d['size']) + '\n'
            + (_('Visibilità: {c} (compare solo in certe condizioni)').format(c=', '.join(d['conds']))
               if d['conds'] else _('Visibilità: sempre')))
