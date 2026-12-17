import os, sys

import gi
gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

APP_ID = 'io.github.vincalkr.BiosInspector'


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_path(os.path.join(os.path.dirname(__file__), 'style.css'))
        display = Gdk.Display.get_default()
        Gtk.StyleContext.add_provider_for_display(display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        from paths import PKG_DIR
        Gtk.IconTheme.get_for_display(display).add_search_path(os.path.join(PKG_DIR, 'icons'))
        Gtk.Window.set_default_icon_name(APP_ID)

    def do_activate(self):
        from .window import Window
        (self.props.active_window or Window(self)).present()


def main():
    return App().run(sys.argv)
