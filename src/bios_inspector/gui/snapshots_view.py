"""Vista "Istantanee": salva la configurazione attuale e confronta (es. prima/dopo un reset del BIOS)."""
from gi.repository import Gtk, Gio, Adw, Pango

from .. import snapshot
from ..i18n import _

CURRENT = '__current__'


class SnapshotsView(Gtk.Paned):
    def __init__(self, win):
        super().__init__(position=330, shrink_start_child=False)
        self.win, self.data, self.cur_snap = win, None, None

        # elenco istantanee
        self.lst = Gtk.ListBox(css_classes=['navigation-sidebar'])
        self.lst.connect('row-selected', lambda *_: self._compare())
        save = Gtk.Button(child=Adw.ButtonContent(label=_('Salva istantanea'), icon_name='document-save-symbolic'),
                          css_classes=['suggested-action', 'pill'])
        save.connect('clicked', lambda *_: self.ask_save())
        self.delete = Gtk.Button(icon_name='user-trash-symbolic', tooltip_text=_('Sposta nel cestino'), css_classes=['flat'])
        self.delete.connect('clicked', lambda *_: self._trash())
        folder = Gtk.Button(icon_name='folder-open-symbolic', tooltip_text=_('Apri la cartella delle istantanee'), css_classes=['flat'])
        folder.connect('clicked', lambda *_: Gtk.FileLauncher(file=Gio.File.new_for_path(self._dir())).launch(self.win, None, None))
        actions = Gtk.Box(spacing=6, margin_start=12, margin_end=12, margin_top=12, margin_bottom=8)
        actions.append(save); actions.append(Gtk.Box(hexpand=True)); actions.append(folder); actions.append(self.delete)
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        left.append(actions)
        left.append(Gtk.Label(label=_('Istantanee salvate'), xalign=0, css_classes=['heading'], margin_start=14, margin_bottom=4))
        left.append(Gtk.ScrolledWindow(child=self.lst, vexpand=True))

        # confronto
        self.against = Gtk.DropDown()
        self.against.connect('notify::selected', lambda *_: self._compare())
        self.t_other = Gtk.CheckButton(label=_('Includi menu di altre CPU'))
        self.t_other.connect('toggled', lambda *_: self._compare())
        top = Gtk.Box(spacing=10, margin_start=16, margin_end=16, margin_top=12, margin_bottom=8)
        top.append(Gtk.Label(label=_('Confronta con:'))); top.append(self.against)
        top.append(Gtk.Box(hexpand=True)); top.append(self.t_other)
        self.summary = Gtk.Label(xalign=0, wrap=True, margin_start=16, margin_end=16, margin_bottom=8, css_classes=['dim-label'])
        self.diffs = Gtk.ListBox(css_classes=['boxed-list'], selection_mode=Gtk.SelectionMode.NONE,
                                 margin_start=16, margin_end=16, margin_bottom=16, valign=Gtk.Align.START)
        self.empty = Adw.StatusPage(icon_name='document-save-symbolic', title=_('Nessuna istantanea'),
                                    description=_('Salva un\'istantanea della configurazione attuale: dopo un reset del BIOS '
                                                'potrai vedere esattamente cosa è cambiato e dove reimpostarlo.'))
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        right.append(top); right.append(self.summary)
        right.append(Gtk.ScrolledWindow(child=self.diffs, vexpand=True))
        self.stack = Gtk.Stack()
        self.stack.add_named(right, 'diff'); self.stack.add_named(self.empty, 'empty')

        self.set_start_child(left); self.set_end_child(self.stack)

    def _dir(self):
        import os
        os.makedirs(snapshot.SNAP_DIR, exist_ok=True)
        return snapshot.SNAP_DIR

    # ---- dati ----------------------------------------------------------------------------
    def set_data(self, meta, rows, menu):
        self.data = (meta, rows, menu)
        self.cur_snap = snapshot.build(meta, rows, menu, note='attuale')
        self.reload_list()

    def reload_list(self, select=None):
        self.snaps = snapshot.list_snapshots()
        while (c := self.lst.get_first_child()): self.lst.remove(c)
        for p, s in self.snaps:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, margin_top=6, margin_bottom=6, margin_start=6)
            title = s['created'].replace('T', '  ')
            box.append(Gtk.Label(label=title, xalign=0, css_classes=['heading']))
            sub = _('BIOS {v} · {n} opzioni').format(v=s['bios_version'], n=len(s['settings'])) + (f" · {s['note']}" if s.get('note') else '')
            box.append(Gtk.Label(label=sub, xalign=0, css_classes=['dim-label', 'caption'], ellipsize=Pango.EllipsizeMode.END))
            row = Gtk.ListBoxRow(child=box); row.path = p
            self.lst.append(row)
        names = [_('Configurazione attuale')] + [s['created'].replace('T', ' ') + (f" ({s['note']})" if s.get('note') else '')
                                              for _, s in self.snaps]
        self.against.set_model(Gtk.StringList.new(names))
        self.against.set_selected(0)
        self.stack.set_visible_child_name('diff' if self.snaps else 'empty')
        self.delete.set_sensitive(bool(self.snaps))
        idx = 0
        if select:
            idx = next((i for i, (p, _) in enumerate(self.snaps) if p == select), 0)
        if self.snaps: self.lst.select_row(self.lst.get_row_at_index(idx))

    # ---- azioni ------------------------------------------------------------------------------
    def ask_save(self):
        if not self.data: return
        dlg = Adw.AlertDialog(heading=_('Salva istantanea'),
                              body=_('Salva tutti i valori attuali del setup e una copia delle variabili EFI. '
                                   'Una nota aiuta a ritrovarla (es. "OC stabile", "prima dell\'aggiornamento").'))
        entry = Adw.EntryRow(title=_('Nota (facoltativa)'))
        grp = Adw.PreferencesGroup(); grp.add(entry); dlg.set_extra_child(grp)
        dlg.add_response('cancel', _('Annulla')); dlg.add_response('ok', _('Salva'))
        dlg.set_response_appearance('ok', Adw.ResponseAppearance.SUGGESTED); dlg.set_default_response('ok')

        def resp(_d, r):
            if r != 'ok': return
            meta, rows, menu = self.data
            p = snapshot.save(snapshot.build(meta, rows, menu, note=entry.get_text().strip()))
            self.reload_list(select=p); self.win.toast(_('Istantanea salvata'))
        dlg.connect('response', resp); dlg.present(self.win)

    def _trash(self):
        row = self.lst.get_selected_row()
        if not row: return
        try:
            Gio.File.new_for_path(row.path).trash(None)
            self.win.toast(_('Istantanea spostata nel cestino'))
        except Exception as e:
            self.win.toast(_('Errore: {e}').format(e=e))
        self.reload_list()

    def compare_with_current(self, path):
        """Seleziona l'istantanea `path` e la confronta con lo stato attuale."""
        self.reload_list(select=path)

    # ---- confronto ------------------------------------------------------------------------------
    def _compare(self):
        while (c := self.diffs.get_first_child()): self.diffs.remove(c)
        row = self.lst.get_selected_row()
        if not row or not self.cur_snap: self.summary.set_text(''); return
        old = snapshot.load(row.path)
        i = self.against.get_selected()
        new = self.cur_snap if i in (0, Gtk.INVALID_LIST_POSITION) else snapshot.load(self.snaps[i - 1][0])
        if new.get('created') == old.get('created'):
            self.summary.set_text(_('Scegli un termine di confronto diverso.')); return
        diffs = [d for d in snapshot.compare(old, new) if self.t_other.get_active() or not d['other']]
        what = _('la configurazione attuale') if new is self.cur_snap else _("l'istantanea del {d}").format(d=new['created'].replace('T', ' '))
        note = '' if old['bios_version'] == new['bios_version'] else \
            _('  Versioni BIOS diverse ({a} → {b}): abbinamento per pagina e nome.').format(a=old['bios_version'], b=new['bios_version'])
        n_def = sum(1 for d in diffs if d.get('to_default'))
        self.summary.set_text(
            (_('{n} differenze tra questa istantanea e {w}').format(n=len(diffs), w=what) if diffs else _('Nessuna differenza con {w}.').format(w=what))
            + (_(' — {n} riportate al default (tipico di un reset).').format(n=n_def) if n_def else '') + note)
        rows = {r['var'] + str(r['off']) + r['name']: r for r in self.data[1]} if self.data else {}
        for d in diffs[:2000]:
            self.diffs.append(self._diff_row(d, rows.get(f"{d['var']}{d['off']}{d['name']}")))

    def _diff_row(self, d, item):
        r = Adw.ActionRow(title=GLibEscape(d['name']), subtitle=GLibEscape(d['path']), subtitle_lines=2)
        sym = {'changed': 'document-edit-symbolic', 'added': 'list-add-symbolic', 'removed': 'list-remove-symbolic'}[d['kind']]
        r.add_prefix(Gtk.Image(icon_name=sym))
        vals = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
        vals.append(Gtk.Label(label=str(d['before']) if d['before'] is not None else '—', css_classes=['diff-before']))
        vals.append(Gtk.Label(label='→'))
        vals.append(Gtk.Label(label=str(d['after']) if d['after'] is not None else '—', css_classes=['diff-after']))
        if d.get('to_default'): vals.append(Gtk.Label(label=_('default'), css_classes=['dim-label', 'caption']))
        r.add_suffix(vals)
        if item is not None:
            b = Gtk.Button(icon_name='go-jump-symbolic', tooltip_text=_('Mostra nel BIOS'), valign=Gtk.Align.CENTER, css_classes=['flat'])
            b.connect('clicked', lambda *_: self.win.show_in_bios(item))
            r.add_suffix(b)
        return r


def GLibEscape(s):
    from gi.repository import GLib
    return GLib.markup_escape_text(s or '')
