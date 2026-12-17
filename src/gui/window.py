"""Finestra principale: header, tre viste (Elenco, Vista BIOS, Istantanee) e azioni."""
import os, threading

from gi.repository import Adw, Gio, GLib, Gtk

from system import read_dmi
import firmware, i18n, ifr, model, report, snapshot, util, vendors
from paths import WORK_DIR
from .bios_view import BiosView
from .options_view import OptionsView
from .snapshots_view import SnapshotsView
from i18n import _


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='BIOS Inspector', default_width=1400, default_height=880)
        self.meta, self.rows, self.menu, self.busy = {}, [], None, False

        self.options = OptionsView(self)
        self.bios = BiosView(self)
        self.snaps = SnapshotsView(self)
        self.views = Adw.ViewStack()
        self.views.add_titled_with_icon(self.bios, 'bios', _('Vista BIOS'), 'computer-symbolic')
        self.views.add_titled_with_icon(self.options, 'list', _('Elenco'), 'view-list-symbolic')
        self.views.add_titled_with_icon(self.snaps, 'snaps', _('Istantanee'), 'document-save-symbolic')

        empty = Adw.StatusPage(icon_name='computer-symbolic', title=_('Nessun BIOS estratto'),
                               description=_('Importa il file del BIOS installato, scaricalo dal produttore '
                                           'oppure leggilo dalla flash per vedere tutte le opzioni.'))
        btns = Gtk.Box(halign=Gtk.Align.CENTER, spacing=12)
        # azione consigliata: download automatico se il produttore lo permette (es. MSI), altrimenti importa
        auto = vendors.can_download(vendors.vendor_info(read_dmi()))
        for lbl, act, primary in ((_('Scarica dal produttore…'), 'win.download', auto),
                                  (_('Importa BIOS…'), 'win.import', not auto),
                                  (_('Leggi dalla flash…'), 'win.flash', False)):
            btns.append(Gtk.Button(label=lbl, action_name=act,
                                   css_classes=['pill'] + (['suggested-action'] if primary else [])))
        empty.set_child(btns)
        self.stack = Gtk.Stack()
        self.stack.add_named(self.views, 'main'); self.stack.add_named(empty, 'empty')

        # header
        self.wtitle = Adw.WindowTitle(title='BIOS Inspector')
        self.switcher = Adw.ViewSwitcher(stack=self.views, policy=Adw.ViewSwitcherPolicy.WIDE)
        hb = Adw.HeaderBar(title_widget=self.switcher)
        self.spinner = Adw.Spinner(visible=False)
        hb.pack_start(Gtk.Button(icon_name='view-refresh-symbolic', action_name='win.refresh',
                                 tooltip_text=_('Rileggi i valori attuali (Ctrl+R)')))
        hb.pack_start(self.spinner)
        menu = Gio.Menu()
        src = Gio.Menu()
        src.append(_('Importa BIOS da file…'), 'win.import')
        src.append(_('Scarica BIOS dal produttore…'), 'win.download')
        src.append(_('Leggi BIOS dalla flash (flashrom)…'), 'win.flash')
        menu.append_section(None, src)
        other = Gio.Menu()
        other.append(_('Salva istantanea…'), 'win.snapshot')
        other.append(_('Esporta report HTML…'), 'win.export')
        menu.append_section(None, other)
        langs = Gio.Menu()
        for code in i18n.available():
            langs.append(i18n.NAMES.get(code, code), f'win.lang::{code}')
        menu.append_submenu(_('Lingua'), langs)
        about = Gio.Menu(); about.append(_('Informazioni'), 'win.about'); menu.append_section(None, about)
        hb.pack_end(Gtk.MenuButton(icon_name='open-menu-symbolic', menu_model=menu, primary=True))

        tv = Adw.ToolbarView(content=self.stack)
        tv.add_top_bar(hb)
        self.banner = Adw.Banner(button_label=_('Autorizza…'), revealed=False)
        self.banner.connect('button-clicked', lambda *_a: self.authorize_vars())
        tv.add_top_bar(self.banner)
        self.info_bar = Gtk.Label(xalign=0, css_classes=['dim-label', 'caption'], margin_start=12, margin_end=12,
                                  margin_top=4, margin_bottom=4, ellipsize=3)
        tv.add_bottom_bar(self.info_bar)
        self.toasts = Adw.ToastOverlay(child=tv)
        self.set_content(self.toasts)

        for name, cb in (('refresh', self.reload), ('import', self.on_import), ('download', self.on_download),
                         ('flash', self.on_flash), ('export', self.on_export), ('snapshot', self.snaps.ask_save),
                         ('about', self.on_about)):
            a = Gio.SimpleAction.new(name, None); a.connect('activate', lambda *_a, f=cb: f()); self.add_action(a)
        lang = Gio.SimpleAction.new_stateful('lang', GLib.VariantType.new('s'), GLib.Variant('s', i18n.current()))
        lang.connect('activate', self._on_lang); self.add_action(lang)
        app.set_accels_for_action('win.refresh', ['<Control>r'])
        app.set_accels_for_action('win.import', ['<Control>o'])
        app.set_accels_for_action('win.snapshot', ['<Control>s'])
        sc = Gtk.ShortcutController()
        sc.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string('<Control>f'),
                                     action=Gtk.CallbackAction.new(self._focus_search)))
        for i, name in enumerate(('bios', 'list', 'snaps'), 1):
            sc.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(f'<Alt>{i}'),
                                         action=Gtk.CallbackAction.new(lambda *_a, n=name: self.views.set_visible_child_name(n) or True)))
        self.add_controller(sc)

        util.LOG = lambda msg: GLib.idle_add(self.toast, msg)
        self.reload(first=True)

    # ---- utilità -------------------------------------------------------------------------
    def toast(self, msg, button=None, cb=None):
        t = Adw.Toast(title=GLib.markup_escape_text(str(msg)), timeout=5)
        if button: t.set_button_label(button); t.connect('button-clicked', lambda *_: cb())
        self.toasts.add_toast(t); return False

    def _focus_search(self, *_a):
        self.views.set_visible_child_name('list'); self.options.search.grab_focus(); return True

    def run_bg(self, work, done, msg):
        if self.busy: return
        self.busy = True; self.spinner.set_visible(True); self.info_bar.set_text(msg)

        def worker():
            try: res, err = work(), None
            except Exception as e: res, err = None, e
            GLib.idle_add(finish, res, err)

        def finish(res, err):
            self.busy = False; self.spinner.set_visible(False)
            if err: self._error(err); self._update_info()
            else: done(res)
        threading.Thread(target=worker, daemon=True).start()

    def _error(self, err):
        import privileged
        if isinstance(err, privileged.AuthCancelled):
            self.toast(_('Autorizzazione annullata'))
        elif isinstance(err, firmware.FlashError):
            self._flash_failed(err)
        elif isinstance(err, privileged.NoAuthAgent):
            dlg = Adw.AlertDialog(heading=_('Impossibile chiedere la password'), body=str(err))
            dlg.add_response('ok', _('OK')); dlg.present(self)
        else:
            self.toast(_('Errore: {e}').format(e=err))

    def authorize_vars(self):
        """Legge con autorizzazione (dialogo polkit del desktop) le variabili protette, poi ricarica."""
        import efivars
        locked = self.meta.get('locked') or []
        if not locked: return

        def work():
            efivars.read_as_root(locked, gui=True)
            meta, rows, menu = model.collect()
            return meta, rows, menu, (snapshot.auto_snapshot(meta, rows, menu) if not meta['locked'] else (None, []))

        def done(res):
            self._loaded(res); self.toast(_('Variabili protette lette'))
        self.run_bg(work, done, _('In attesa dell\'autorizzazione…'))

    # ---- caricamento -------------------------------------------------------------------------
    def reload(self, first=False):
        if not ifr.has_ifr():
            self.stack.set_visible_child_name('empty'); self._update_info(); return

        def work():
            meta, rows, menu = model.collect()
            # istantanea automatica solo se tutte le variabili sono leggibili (altrimenti sarebbe incompleta)
            auto = (snapshot.auto_snapshot(meta, rows, menu) if not meta['locked'] else (None, []))
            return meta, rows, menu, auto
        self.run_bg(work, self._loaded, _('Lettura variabili EFI…'))

    def _loaded(self, res):
        self.meta, self.rows, self.menu, (auto_path, diffs) = res
        for v in (self.options, self.bios, self.snaps): v.set_data(self.meta, self.rows, self.menu)
        self.stack.set_visible_child_name('main')
        self._update_info()
        locked = self.meta.get('locked') or []
        self.banner.set_title(_('Variabili del setup leggibili solo dall\'amministratore: {n}. Alcuni valori mancano.')
                              .format(n=len(locked)))
        self.banner.set_revealed(bool(locked))
        relevant = [d for d in diffs if not d['other']]
        if auto_path and relevant:
            prev = snapshot.list_snapshots()
            prev_path = prev[1][0] if len(prev) > 1 else None
            n_def = sum(1 for d in relevant if d.get('to_default'))
            msg = _("Configurazione BIOS cambiata: {n} differenze dall'ultima istantanea").format(n=len(relevant))
            if n_def: msg += _(' ({n} tornate al default)').format(n=n_def)
            self.toast(msg, _('Vedi'), lambda: self._show_diff(prev_path))

    def _show_diff(self, path):
        self.views.set_visible_child_name('snaps')
        if path: self.snaps.compare_with_current(path)

    def _update_info(self):
        vi = self.meta.get('vendor') if self.meta else vendors.vendor_info(read_dmi())
        if not vi: return
        cpu = self.meta.get('cpu', '') if self.meta else ''
        var = self.meta.get('variant') if self.meta else None
        self.info_bar.set_text(f"{vi['vendor']} · {vi['board']} · BIOS {vi['bios_vendor']} {vi['version']}"
                               + (f" · {cpu}" if cpu else '') + (_(' (menu AMD {v})').format(v=var) if var else ''))
        self.wtitle.set_subtitle(vi['board'])

    def show_in_bios(self, item):
        if not self.menu or not self.menu.locate(item):
            self.toast(_('Questa opzione non compare in nessuna pagina del menu')); return
        self.views.set_visible_child_name('bios')   # prima rendi visibile la vista, poi apri la pagina
        self.bios.show_item(item)

    # ---- sorgenti del BIOS ----------------------------------------------------------------------
    def _extract(self, get_path, msg):
        def work():
            firmware.extract(get_path())
            meta, rows, menu = model.collect()
            return meta, rows, menu, (snapshot.auto_snapshot(meta, rows, menu) if not meta['locked'] else (None, []))

        def done(res):
            self._loaded(res); self.toast(_('BIOS estratto: dati aggiornati'))
        self.run_bg(work, done, msg)

    def on_import(self):
        dlg = Gtk.FileDialog(title=_('Seleziona il BIOS (zip/exe del produttore, .CAP, .ROM, .BIN…)'))

        def picked(d, res):
            try: f = d.open_finish(res)
            except GLib.Error: return
            self._extract(lambda: f.get_path(), _('Estrazione BIOS…'))
        dlg.open(self, None, picked)

    def on_download(self):
        vi = self.meta.get('vendor') if self.meta else None
        if not vi:
            from system import read_dmi
            vi = vendors.vendor_info(read_dmi())
        if not vendors.can_download(vi):
            Gtk.UriLauncher(uri=vi['support_url']).launch(self, None, None)
            self.toast(_('Download automatico non disponibile per {p}: scarica il BIOS {v} dalla pagina aperta e usa «Importa BIOS».')
                       .format(p=vi['vendor'], v=vi['version']))
            return
        dlg = Adw.AlertDialog(heading=_('Scarica BIOS {p}').format(p=vi['vendor'].split()[0]),
                              body=_('Scarica la versione effettivamente installata: con una versione diversa '
                                   'gli offset possono non corrispondere e i valori risultano sbagliati.'))
        grp = Adw.PreferencesGroup()
        board = Adw.EntryRow(title=_('Codice scheda'), text=vi.get('board_code') or '')
        ver = Adw.EntryRow(title=_('Versione'), text=vendors.msi_version(vi['version']))
        grp.add(board); grp.add(ver); dlg.set_extra_child(grp)
        dlg.add_response('cancel', _('Annulla')); dlg.add_response('ok', _('Scarica ed estrai'))
        dlg.set_response_appearance('ok', Adw.ResponseAppearance.SUGGESTED); dlg.set_default_response('ok')

        def resp(_d, r):
            if r != 'ok': return
            v, b = ver.get_text().strip(), board.get_text().strip()
            if v and b: self._extract(lambda: vendors.download_msi(v, b), _('Download BIOS {b} v{v}…').format(b=b, v=v))
        dlg.connect('response', resp); dlg.present(self)

    def on_flash(self):
        import shutil
        if not shutil.which('flashrom'):
            return self._offer_flashrom_install()
        dlg = Adw.AlertDialog(heading=_('Leggi il BIOS dalla flash'),
                              body=_('Usa flashrom in sola lettura per copiare il firmware dalla memoria della scheda. '
                                   'Il sistema chiederà la password di amministratore con il suo dialogo. Su molte schede '
                                   'moderne la lettura è bloccata dal chipset: in quel caso usa il file del produttore.'))
        dlg.add_response('cancel', _('Annulla')); dlg.add_response('ok', _('Leggi'))
        dlg.set_response_appearance('ok', Adw.ResponseAppearance.SUGGESTED)

        def resp(_d, r):
            if r != 'ok': return
            os.makedirs(WORK_DIR, exist_ok=True)
            self._extract(lambda: firmware.dump_flash(os.path.join(WORK_DIR, 'flash.bin'), gui=True),
                          _('Lettura della flash…'))
        dlg.connect('response', resp); dlg.present(self)

    def _flash_failed(self, err):
        """Lettura della flash fallita: spiega il motivo e propone l'alternativa giusta per il produttore."""
        vi = self.meta.get('vendor') if self.meta else vendors.vendor_info(read_dmi())
        dlg = Adw.AlertDialog(heading=_('Impossibile leggere la flash'),
                              body=str(err) + '\n\n' + _('Puoi ottenere lo stesso firmware dal file del produttore '
                                                          '(stessa versione installata).'))
        dlg.add_response('close', _('Chiudi'))
        dlg.add_response('import', _('Importa BIOS…'))
        if vendors.can_download(vi):
            dlg.add_response('download', _('Scarica dal produttore…'))
            dlg.set_response_appearance('download', Adw.ResponseAppearance.SUGGESTED)
            dlg.set_default_response('download')
        else:
            dlg.set_response_appearance('import', Adw.ResponseAppearance.SUGGESTED)
            dlg.set_default_response('import')
        dlg.connect('response', lambda _d, r: self.on_download() if r == 'download'
                    else (self.on_import() if r == 'import' else None))
        dlg.present(self)

    def _offer_flashrom_install(self):
        import privileged
        cmd = privileged.install_command('flashrom')
        body = _('Per leggere il BIOS dalla flash serve il programma flashrom, che non è installato.')
        dlg = Adw.AlertDialog(heading=_('flashrom non installato'))
        dlg.add_response('cancel', _('Annulla'))
        if cmd:
            body += '\n\n' + _('Posso installarlo ora con il gestore pacchetti del sistema: '
                                 'ti verrà chiesta la password di amministratore.') + f'\n\n{" ".join(cmd)}'
            dlg.add_response('install', _('Installa'))
            dlg.set_response_appearance('install', Adw.ResponseAppearance.SUGGESTED)
            dlg.set_default_response('install')
        else:
            body += '\n\n' + _('Installalo con il gestore pacchetti della tua distribuzione, poi riprova.')
        dlg.set_body(body)

        def resp(_d, r):
            if r != 'install': return

            def done(_res):
                self.toast(_('flashrom installato')); self._update_info(); self.on_flash()
            self.run_bg(lambda: privileged.install_package('flashrom'), done, _('Installazione di flashrom…'))
        dlg.connect('response', resp); dlg.present(self)

    # ---- altro ------------------------------------------------------------------------------------
    def on_export(self):
        if not self.rows: return
        dlg = Gtk.FileDialog(title=_('Esporta report HTML'), initial_name='report.html')

        def picked(d, res):
            try: f = d.save_finish(res)
            except GLib.Error: return
            report.export_html(self.meta, self.rows, f.get_path()); self.toast(_('Esportato: {f}').format(f=f.get_basename()))
        dlg.save(self, None, picked)

    def _on_lang(self, action, value):
        code = value.get_string()
        if code == i18n.current(): return
        action.set_state(value); i18n.save_lang(code); i18n.set_lang(code)
        self.toast(_('Lingua cambiata: riavvia per applicarla ovunque'), _('Riavvia'), self._restart)

    def _restart(self):
        import sys
        from paths import FROZEN
        exe = os.environ.get('APPIMAGE') or sys.executable
        args = [exe] if (FROZEN or os.environ.get('APPIMAGE')) else [sys.executable, sys.argv[0]]
        os.execv(exe, args)

    def on_about(self):
        from version import __version__
        from version import __author__, __url__, __version__
        Adw.AboutDialog(application_name='BIOS Inspector', application_icon='io.github.vincalkr.BiosInspector', version=__version__,
                        developer_name=__author__, developers=[f'{__author__} https://github.com/vincalkr'],
                        website=__url__, issue_url=__url__ + '/issues', license_type=Gtk.License.MIT_X11,
                        copyright=f'© 2026 {__author__}',
                        comments=_('Legge tutte le opzioni del setup BIOS UEFI (anche nascoste) dai menu IFR del firmware '
                                   'e le incrocia con le variabili EFI attuali. Solo lettura.')).present(self)
