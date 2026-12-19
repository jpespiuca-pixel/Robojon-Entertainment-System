"""Painel da sessão gráfica Robojon para GTK 3 e X11."""

from datetime import datetime
from pathlib import Path
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GdkPixbuf, GdkX11, GLib, Gtk, Pango, Wnck

from .runtime import load_settings
from .wallpaper import Wallpaper

HEIGHT = 64
LAUNCHER = "/usr/local/bin/robojon"
LOGO = Path(__file__).with_name("assets") / "robojon.svg"
ACCENTS = {"aurora": "#7ef5ff", "coral": "#ff9a7e", "lunar": "#cbacff", "solar": "#ffdc5f"}
CSS = """
@define-color accent %s;
window { background: #080f27; border-top: 1px solid #293654; color: white; }
button {
    background: transparent; border: none; box-shadow: none; text-shadow: none;
    color: #edf3ff; padding: 0 9px; min-height: 44px; min-width: 26px;
    border-radius: 12px; -gtk-icon-shadow: none;
}
button.brand {
    font: bold 17px "DejaVu Sans"; padding: 0 14px 0 9px;
    background: #192749; color: @accent;
}
button.task { background: #111d3a; font: 13px "DejaVu Sans"; }
button.current { background: #203658; box-shadow: inset 0 -3px @accent; }
button:hover { background: #284169; color: @accent; }
button:active { background: #335077; }
separator { background: #314262; min-width: 1px; }
#time { color: @accent; font: bold 16px "DejaVu Sans"; }
#date { color: #b7c6e4; font: 11px "DejaVu Sans"; }
"""


def icon(name, fallback=None, size=24):
    if fallback and not Gtk.IconTheme.get_default().has_icon(name):
        name = fallback
    image = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.LARGE_TOOLBAR)
    image.set_pixel_size(size)
    return image


def button(title, image, caption="", style=""):
    widget = Gtk.Button()
    widget.set_tooltip_text(title)
    widget.get_accessible().set_name(title)
    widget.set_valign(Gtk.Align.CENTER)
    widget.set_focus_on_click(False)
    if style:
        widget.get_style_context().add_class(style)
    content = Gtk.Box(spacing=8)
    content.set_halign(Gtk.Align.FILL if style == "task" and caption else Gtk.Align.CENTER)
    content.add(image)
    if caption:
        label = Gtk.Label(label=caption)
        label.set_ellipsize(Pango.EllipsizeMode.END)
        label.set_max_width_chars(1 if style == "task" else 20)
        label.set_xalign(0)
        content.pack_start(label, True, True, 0)
    widget.add(content)
    return widget


def toggle_window(widget, window):
    if window.is_active() and not window.is_minimized():
        window.minimize()
    else:
        timestamp = Gtk.get_current_event_time()
        workspace = window.get_workspace()
        if workspace and workspace != window.get_screen().get_active_workspace():
            workspace.activate(timestamp)
        window.activate_transient(timestamp)


def window_icon(window):
    name = (window.get_class_group_name() or "").lower()
    if "terminal" in name:
        return icon("utilities-terminal-symbolic")
    if "xfce" in name or "xfwm" in name:
        return icon("preferences-system-symbolic")
    if not window.get_icon_is_fallback() and window.get_icon():
        return Gtk.Image.new_from_pixbuf(window.get_icon())
    return icon("application-x-executable-symbolic")


class Tasks(Gtk.Box):
    """Mantém a lista de tarefas limitada ao espaço entre os dois grupos fixos."""

    def __init__(self):
        super().__init__()
        self.items = Gtk.Box(spacing=4)
        self.pack_start(self.items, True, False, 0)
        self.width = 0
        self.pending = False
        self.connect("size-allocate", self.allocated)
        self.handle = Wnck.Handle.new(Wnck.ClientType.PAGER)
        self.handle.set_default_icon_size(24)
        self.screen = self.handle.get_default_screen()
        self.screen.connect("window-opened", self.watch)
        self.screen.connect("window-closed", self.schedule)
        self.screen.connect("active-window-changed", self.schedule)
        self.screen.force_update()

    def watch(self, screen, window):
        for signal in ("name-changed", "state-changed", "icon-changed"):
            window.connect(signal, self.schedule)
        self.schedule()

    def allocated(self, box, rect):
        if rect.width != self.width:
            self.width = rect.width
            self.schedule()

    def schedule(self, *args):
        if not self.pending:
            self.pending = True
            GLib.idle_add(self.refresh)

    def clear(self):
        for widget in self.items.get_children():
            widget.destroy()

    def refresh(self):
        self.pending = False
        self.clear()
        windows = [w for w in self.screen.get_windows() if not w.is_skip_tasklist()
                   and w.get_window_type() in (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)]
        if not windows or self.width < 48:
            return
        slots = min(len(windows), self.width // 48)
        width = min(184, self.width // slots - 4)
        if slots < len(windows):
            menu = Gtk.Menu()
            for window in windows[slots - 1:]:
                item = Gtk.MenuItem.new_with_label(window.get_name()[:60])
                item.connect("activate", toggle_window, window)
                menu.append(item)
            menu.show_all()
            more = Gtk.MenuButton()
            more.set_tooltip_text("Mais janelas")
            more.add(icon("view-more-horizontal-symbolic"))
            more.set_popup(menu)
            more.set_valign(Gtk.Align.CENTER)
            self.items.pack_end(more, False, False, 0)
            slots -= 1
        for window in windows[:slots]:
            name = window.get_name()
            caption = name if width >= 110 else ""
            item = button(name, window_icon(window), caption, "task")
            item.set_size_request(width, -1)
            if window.is_active():
                item.get_style_context().add_class("current")
            item.connect("clicked", toggle_window, window)
            self.items.add(item)
        self.items.show_all()


class Panel(Gtk.Window):
    def __init__(self):
        super().__init__(title="Painel Robojon")
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.set_accept_focus(False)
        self.set_focus_on_map(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_decorated(False)
        self.set_resizable(False)
        self.stick()
        self.connect("destroy", Gtk.main_quit)

        self.css = Gtk.CssProvider()
        self.accent = None
        Gtk.StyleContext.add_provider_for_screen(
            self.get_screen(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.row = Gtk.Box(spacing=5, margin_start=14, margin_end=17)
        self.add(self.row)
        logo = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(LOGO), 36, 36, True)
        self.brand = button("Menu Robojon", Gtk.Image.new_from_pixbuf(logo), "Robojon", "brand")
        self.brand.connect("clicked", self.launch, (LAUNCHER, "--desktop"))
        self.row.add(self.brand)
        self.separator()
        self.shortcut("Jogos", icon("input-gaming"), LAUNCHER)
        self.shortcut("Arquivos", icon("folder"), "thunar")
        self.shortcut("Documentos", icon("libreoffice-writer", "x-office-document"), LAUNCHER, "--documents")
        self.shortcut("Firefox ESR", icon("firefox-esr", "web-browser-symbolic"), "firefox-esr")
        self.shortcut("Terminal", icon("utilities-terminal-symbolic"), "xfce4-terminal")
        self.tasks = Tasks()
        self.wallpaper = Wallpaper(self.tasks.screen)
        self.row.pack_start(self.tasks, True, True, 6)
        self.shortcut("Volume", icon("audio-volume-high-symbolic"), "pavucontrol")
        self.shortcut("Conectar à rede", icon("network-wireless-signal-excellent-symbolic"),
                      "xfce4-terminal", "--execute", "nmtui", "connect")
        self.shortcut("Sistema", icon("preferences-system-symbolic"), LAUNCHER, "--system")
        self.separator()
        clock = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=1)
        self.time = Gtk.Label(name="time")
        self.date = Gtk.Label(name="date")
        clock.add(self.time)
        clock.add(self.date)
        self.row.add(clock)
        self.update_clock()
        GLib.timeout_add_seconds(2, self.update_clock)

        self.get_screen().connect("monitors-changed", self.place)
        self.get_screen().connect("size-changed", self.place)
        self.connect("realize", self.place)
        self.show_all()

    def separator(self):
        self.row.add(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL,
                                   margin_top=17, margin_bottom=17, margin_start=6, margin_end=6))

    def shortcut(self, title, image, *command):
        item = button(title, image)
        item.connect("clicked", self.launch, command)
        self.row.add(item)

    def launch(self, widget, command):
        try:
            GLib.spawn_async(command, flags=GLib.SpawnFlags.SEARCH_PATH)
        except GLib.Error as error:
            dialog = Gtk.MessageDialog(
                transient_for=self, message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.CLOSE, text="Não foi possível abrir o aplicativo.")
            dialog.format_secondary_text(error.message)
            dialog.connect("response", lambda dialog, response: dialog.destroy())
            dialog.show()

    def update_clock(self):
        now = datetime.now()
        self.time.set_text(now.strftime("%H:%M"))
        self.date.set_text(now.strftime("%d/%m/%Y"))
        settings = load_settings()
        self.wallpaper.set_mode(settings.wallpaper)
        accent = ACCENTS.get(settings.theme, ACCENTS["aurora"])
        if accent != self.accent:
            self.accent = accent
            self.css.load_from_data((CSS % accent).encode())
        return True

    def place(self, *_):
        display = self.get_display()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        if not monitor or not self.get_realized():
            return
        rect = monitor.get_geometry()
        top = rect.y + rect.height - HEIGHT
        self.tasks.clear()
        self.tasks.schedule()
        self.set_size_request(rect.width, HEIGHT)
        self.resize(rect.width, HEIGHT)
        self.move(rect.x, top)

        # EWMH usa pixels físicos da raiz X11, inclusive em HiDPI.
        scale = monitor.get_scale_factor()
        root_height = self.get_screen().get_root_window().get_height()
        bottom = (root_height - top) * scale
        left, right = rect.x * scale, (rect.x + rect.width) * scale - 1
        partial = f"0, 0, 0, {bottom}, 0, 0, 0, 0, 0, 0, {left}, {right}"
        display.sync()
        xid = GdkX11.X11Window.get_xid(self.get_window())
        subprocess.run(["xprop", "-id", str(xid), "-f", "_NET_WM_STRUT_PARTIAL", "32c",
                        "-set", "_NET_WM_STRUT_PARTIAL", partial], check=False)


if __name__ == "__main__":
    panel = Panel()
    Gtk.main()
