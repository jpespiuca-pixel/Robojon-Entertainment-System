"""Papel de parede da sessão X11, compartilhado entre os monitores."""

from math import ceil
import os
from pathlib import Path
import time
from zipfile import BadZipFile, ZipFile

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

ASSETS = Path(__file__).with_name("assets")
FPS = 12
FRAMES = 120


class Wallpaper:
    """Usa o relógio monotônico para pular quadros quando o PC está ocupado."""

    def __init__(self, screen):
        self.screen = screen
        self.display = Gdk.Display.get_default()
        self.windows = []
        self.archive = self.mode = self.surface = self.frame = None
        self.timer = None
        runtime = os.getenv("XDG_RUNTIME_DIR")
        self.playing = Path(runtime) / "robojon-playing" if runtime else None
        root = self.display.get_default_screen()
        root.connect("monitors-changed", self._layout)
        root.connect("size-changed", self._layout)
        self._layout()

    def _layout(self, *_):
        for window, _ in self.windows:
            window.destroy()
        self.windows.clear()
        for index in range(self.display.get_n_monitors()):
            monitor = self.display.get_monitor(index)
            area = monitor.get_geometry()
            window = Gtk.Window(title="Fundo Robojon")
            window.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
            window.set_decorated(False)
            window.set_deletable(False)
            window.set_skip_taskbar_hint(True)
            window.set_skip_pager_hint(True)
            window.set_accept_focus(False)
            window.set_focus_on_map(False)
            window.set_keep_below(True)
            window.stick()
            window.set_app_paintable(True)
            window.connect("draw", self._draw)
            window.set_size_request(area.width, area.height)
            window.move(area.x, area.y)
            window.show()
            self.windows.append((window, monitor))

    def _draw(self, window, cr):
        if self.surface is None:
            cr.set_source_rgb(.03, .06, .15)
        else:
            width, height = window.get_allocated_width(), window.get_allocated_height()
            w, h = self.surface.get_width(), self.surface.get_height()
            scale = max(width / w, height / h)
            cr.translate((width - scale * w) / 2, (height - scale * h) / 2)
            cr.scale(scale, scale)
            cr.set_source_surface(self.surface, 0, 0)
        cr.paint()
        return True

    def set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        if self.timer is not None:
            GLib.source_remove(self.timer)
            self.timer = None
        if self.archive:
            self.archive.close()
            self.archive = None
        self.frame = None
        if mode in ("blackhole", "still"):
            try:
                self.archive = ZipFile(ASSETS / "horizonte.zip")
            except (OSError, BadZipFile):
                pass
        self._load(0)
        for window, _ in self.windows:
            window.queue_draw()
        if mode == "blackhole" and self.archive:
            self.started = time.monotonic()
            self.timer = GLib.timeout_add(ceil(1000 / FPS), self._tick)
        elif self.archive:
            self.archive.close()
            self.archive = None

    def _load(self, index):
        # Manter só um quadro decodificado. Sem arquivo ou JPEG válido, usar Órbita.
        if self.archive:
            try:
                data = self.archive.read(f"{index:03}.jpg")
                loader = GdkPixbuf.PixbufLoader.new_with_type("jpeg")
                loader.write(data)
                loader.close()
                self.surface = Gdk.cairo_surface_create_from_pixbuf(loader.get_pixbuf(), 1)
                self.frame = index
                return
            except (KeyError, BadZipFile, OSError, RuntimeError, GLib.Error):
                self.archive.close()
                self.archive = None
        self.frame = None
        try:
            image = GdkPixbuf.Pixbuf.new_from_file(str(ASSETS / "orbita.png"))
            self.surface = Gdk.cairo_surface_create_from_pixbuf(image, 1)
        except GLib.Error:
            self.surface = None

    def _visible(self):
        if self.playing:
            # O menu pode ter sido encerrado antes de apagar o marcador.
            try:
                pid = int(self.playing.read_text(encoding="ascii"))
                if Path(f"/proc/{pid}").is_dir():
                    return []
            except (OSError, ValueError):
                pass
        workspace = self.screen.get_active_workspace()
        covered = set()
        for task in self.screen.get_windows():
            if not (task.is_fullscreen() or task.is_maximized()) or task.is_minimized():
                continue
            if workspace and not task.is_visible_on_workspace(workspace):
                continue
            # As coordenadas do Wnck são em pixels físicos, as do GDK são lógicas.
            x, y, width, height = task.get_geometry()
            for monitor_index, (_, monitor) in enumerate(self.windows):
                rect = monitor.get_geometry()
                scale = monitor.get_scale_factor()
                if (x <= (rect.x + rect.width / 2) * scale < x + width and
                        y <= (rect.y + rect.height / 2) * scale < y + height):
                    covered.add(monitor_index)
        return [w for i, (w, _) in enumerate(self.windows) if i not in covered]

    def _tick(self):
        self.timer = None
        visible = self._visible()
        delay = 500
        if visible:
            elapsed = int((time.monotonic() - self.started) * FPS)
            index = elapsed % FRAMES
            if index != self.frame:
                self._load(index)
                for window in visible:
                    window.queue_draw()
            # Desconta o tempo de decodificação para manter o ciclo em dez segundos.
            deadline = self.started + (elapsed + 1) / FPS
            delay = max(1, ceil((deadline - time.monotonic()) * 1000))
        if self.archive:
            self.timer = GLib.timeout_add(delay, self._tick)
        return GLib.SOURCE_REMOVE
