"""Ponto de entrada do Robojon Entertainment System."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame as pg
try:
    from pygame._sdl2 import controller
except ImportError:
    controller = None

from . import runtime as rt
from .ui import SIZE, COLUMNS, PAGE_SIZE, View
from . import apps, session, system
from .sound import Chimes


def library(windowed):
    command = (sys.executable, *(("-I",) if sys.flags.isolated else ()), "-m", "robojon.orbita")
    if windowed:
        command += ("--windowed",)
    games = [rt.Game("orbita", "Órbita", command)]
    for name, title in (("luanti", "Luanti"), ("trigger-rally", "Trigger Rally"),
                        ("neverball", "Neverball")):
        binary = rt.which_tool(name)
        if binary:
            games.append(rt.Game(name, title, (binary,)))
    steam, *others = rt.games()
    games.insert(3, steam)
    return games + others


class Menu:
    def __init__(self, windowed):
        self.windowed = windowed
        self.chimes = Chimes()
        self.games = library(windowed)
        self.settings = rt.load_settings()
        self.hw = rt.detect()
        self.games.sort(key=lambda game: game.id not in self.settings.favorites)
        self.live = Path("/run/live/medium/live/filesystem.squashfs").is_file()
        performance = ["profile", "hud"]
        if rt.which_tool("gamescope"):
            performance.append("scaling")

        services = ["volume", "audio", "display", "wifi", "network", "bluetooth"]
        system_menu = ["suspend", "reboot", "shutdown"]
        if self.live and shutil.which("calamares-install-debian"):
            system_menu.insert(0, "install")
        elif not self.live and Path("/usr/local/bin/robojon").exists():
            system_menu.insert(0, "update")
        home = ["performance", "devices", "look", "refresh", "terminal", "desktop", "power"]
        self.pages = [[], performance, services, system_menu, home, ["theme", "sounds", "wallpaper"], []]
        self.applications = []
        self.cursor = 0
        self.confirm = None
        self.network = ""
        self.volume = None
        self.battery = system.battery()
        self.storage = system.storage()
        self.index = self.row = self.tab = 0
        self.message = ""
        self.pads = {}
        self.ps_pads = set()
        self.active_pad = None
        self.axes = {}
        self.running = True
        self.dirty = True
        self.external = []

    @property
    def playstation(self):
        return self.active_pad in self.ps_pads

    @property
    def options(self):
        return self.pages[self.tab]

    def change_tab(self, index):
        self.tab = index
        self.row = 0
        if self.tab == 6:
            self.applications = apps.list_apps()
            self.cursor = 0
            self.view.app_icon.cache_clear()
        if self.tab in (2, 4):
            self.volume = system.volume()
            self.network = system.network()
            self.battery = system.battery()
        if self.tab in (3, 4):
            self.storage = system.storage()

    def favorite(self):
        game = self.games[self.index]
        favorites = self.settings.favorites
        if game.id in favorites:
            favorites.remove(game.id)
        else:
            favorites.append(game.id)
        try:
            rt.save_settings(self.settings)
        except OSError:
            self.settings = rt.load_settings()
            raise
        self.games = library(self.windowed)
        self.games.sort(key=lambda g: g.id not in favorites)
        self.index = next((i for i, item in enumerate(self.games) if item.id == game.id), 0)

    def open_display(self):
        pg.display.init()
        pg.font.init()
        pg.display.set_caption("Robojon Entertainment System")
        self.display = (pg.display.set_mode((1152, 648)) if self.windowed
                        else pg.display.set_mode((0, 0), pg.FULLSCREEN))
        self.area = pg.Rect((0, 0), SIZE).fit(self.display.get_rect())
        self.display.fill((4, 8, 22))
        self.view = View()
        pg.display.set_icon(self.view.mascot)
        self.dirty = True

    def render(self):
        frame = self.view.draw(self)
        self.display.blit(pg.transform.smoothscale(frame, self.area.size), self.area)
        pg.display.flip()
        self.dirty = False

    def setting(self, direction=1, confirmed=False):
        key = self.options[self.row]
        if key in ("performance", "devices", "power", "look"):
            self.change_tab({"performance": 1, "devices": 2, "power": 3, "look": 5}[key])
        elif key in ("install", "shutdown", "reboot", "suspend", "update") and not confirmed:
            self.confirm = key
        elif key == "volume":
            self.volume = system.change_volume(direction * 5)
            if self.volume is None:
                self.message = "Nenhuma saída de áudio disponível."
        elif key in ("shutdown", "reboot", "suspend"):
            self.external.append(system.power(key))
        elif key in ("terminal", "audio", "display", "wifi", "network", "bluetooth", "update"):
            self.external.append(system.tool(key))
            pg.display.iconify()
        elif key == "desktop":
            self.change_tab(6)
        elif key == "install":
            subprocess.Popen(["calamares-install-debian"])
            self.running = False
        elif key == "refresh":
            self.games = library(self.windowed)
            self.games.sort(key=lambda game: game.id not in self.settings.favorites)
            self.index = 0
            self.view.cover.cache_clear()
            self.view.backdrop.cache_clear()
            self.message = "Biblioteca atualizada."
        else:
            choices = {"theme": rt.THEMES, "profile": rt.PROFILES, "wallpaper": rt.WALLPAPERS}
            if key in choices:
                values = choices[key]
                i = values.index(getattr(self.settings, key))
                setattr(self.settings, key, values[(i + direction) % len(values)])
            else:
                setattr(self.settings, key, not getattr(self.settings, key))
            try:
                rt.save_settings(self.settings)
            except OSError:
                self.settings = rt.load_settings()
                raise

    def desktop(self, action, value):
        count = len(self.applications)
        if action in ("favorite", "windows"):
            pg.display.iconify()
        elif action in ("go", "app") and count:
            if action == "app":
                self.cursor = value
            apps.launch(self.applications[self.cursor])
            pg.display.iconify()
        elif count and action in ("left", "right", "up", "down", "page"):
            step = {"left": -1, "right": 1, "up": -COLUMNS, "down": COLUMNS,
                    "page": (value or 0) * PAGE_SIZE}[action]
            if action in ("left", "right"):
                self.cursor = (self.cursor + step) % count
            else:
                self.cursor = min(count - 1, max(0, self.cursor + step))

    def play(self, game=None):
        game = game or self.games[self.index]
        if not game.available:
            self.message = game.hint
            return
        self.chimes.close()
        if game.kind != "native":
            self.external.append(rt.launch(game, self.settings, self.hw))
            pg.display.iconify()
            return

        # Libera a tela e a memória das capas enquanto o jogo está rodando.
        self.view.backdrop.cache_clear()
        self.view.cover.cache_clear()
        del self.view
        pg.display.quit()
        try:
            with session.playing():
                process = rt.launch(game, self.settings, self.hw)
                if process.wait():
                    self.message = "O jogo retornou um erro. Confira o driver e as opções de desempenho."
        finally:
            self.open_display()
            self.axes.clear()

    def act(self, action, value=None):
        self.dirty, self.message = True, ""
        previous = (self.tab, self.index, self.row, self.cursor)
        try:
            if self.confirm:
                self.confirm = None
                if action in ("go", "confirm"):
                    self.setting(confirmed=True)
            elif action == "terminal":
                self.external.append(system.tool("terminal"))
                pg.display.iconify()
            elif action == "steam":
                self.play(next(g for g in self.games if g.id == "steam"))
            elif action == "favorite" and not self.tab:
                self.favorite()
            elif action == "quick":
                self.change_tab(3 if value == "power" else 2)
                if value != "power":
                    self.row = self.options.index(value)
            elif action == "apps":
                self.change_tab(6)
            elif action in ("tab", "previous"):
                cycle = (0, 4, 6)
                current = self.tab if self.tab in cycle else 4
                target = cycle[(cycle.index(current) + (1 if action == "tab" else -1)) % len(cycle)]
                self.change_tab(target if value is None else value)
            elif action == "back":
                if value == "pad" and not self.tab:
                    self.index = 0
                elif self.tab in (1, 2, 3, 5):
                    focus = self.pages[4].index({1: "performance", 2: "devices", 3: "power", 5: "look"}[self.tab])
                    self.change_tab(4)
                    self.row = focus
                elif self.tab:
                    self.change_tab(0)
                else:
                    self.running = False
            elif self.tab == 6:
                self.desktop(action, value)
            elif action == "game":
                if self.index == value:
                    self.play()
                else:
                    self.index = value
            elif action == "palette" and self.tab == 5:
                self.row = 0
                self.setting(value - rt.THEMES.index(self.settings.theme))
            elif action == "setting":
                self.row = value
                self.setting()
            elif action == "go":
                self.setting() if self.tab else self.play()
            elif action in ("up", "down", "left", "right"):
                step = -1 if action in ("up", "left") else 1
                if not self.tab:
                    self.index = (self.index + step) % len(self.games)
                elif action in ("up", "down"):
                    self.row = (self.row + step) % len(self.options)
                elif self.options[self.row] in ("profile", "hud", "scaling", "volume", "theme", "sounds", "wallpaper"):
                    self.setting(step)
            if not self.settings.sounds:
                self.chimes.close()
            elif action == "back":
                self.chimes.play("back")
            elif action in ("go", "setting") and previous[0]:
                self.chimes.play("select" if previous[0] != 5 else "hello")
            elif previous != (self.tab, self.index, self.row, self.cursor) or self.tab == 5:
                self.chimes.play("move")
        except (OSError, ValueError) as error:
            self.message = f"Não foi possível concluir. {error}"

    def pad_action(self, action, event):
        if action:
            self.active_pad = getattr(event, "instance_id", self.active_pad)
            self.act(action, "pad" if action == "back" else None)

    def event(self, e):
        if e.type == pg.QUIT:
            self.running = False
        elif e.type == pg.KEYDOWN:
            if e.key == pg.K_t and e.mod & pg.KMOD_CTRL and e.mod & pg.KMOD_ALT:
                self.act("terminal")
                return
            action = {pg.K_LEFT: "left", pg.K_RIGHT: "right", pg.K_UP: "up", pg.K_DOWN: "down",
                      pg.K_TAB: "previous" if getattr(e, "mod", 0) & pg.KMOD_SHIFT else "tab",
                      pg.K_s: "steam", pg.K_d: "apps", pg.K_f: "favorite", pg.K_ESCAPE: "back", pg.K_RETURN: "go",
                      pg.K_KP_ENTER: "go", pg.K_SPACE: "go"}.get(e.key)
            if action:
                self.act(action)
        elif e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            x, y = e.pos
            point = ((x-self.area.x)*SIZE[0]//self.area.w, (y-self.area.y)*SIZE[1]//self.area.h)
            for box, action in self.view.hits:
                if box.collidepoint(point):
                    self.act(*action)
                    break
        elif e.type == pg.MOUSEWHEEL and e.y:
            self.act("up" if e.y > 0 else "down")
        elif e.type in (pg.WINDOWEXPOSED, pg.WINDOWRESTORED, pg.WINDOWFOCUSGAINED):
            self.dirty = True
        elif e.type == pg.JOYDEVICEADDED:
            try:
                stick = pg.joystick.Joystick(e.device_index)
                mapped = controller and controller.is_controller(e.device_index)
                self.active_pad = stick.get_instance_id()
                self.pads[self.active_pad] = controller.Controller(e.device_index) if mapped else stick
                name = stick.get_name().lower()
                if (stick.get_guid().lower()[8:12] == "4c05" or
                        any(label in name for label in ("dualsense", "dualshock", "playstation", "ps4", "ps5"))):
                    self.ps_pads.add(self.active_pad)
                self.dirty = True
            except pg.error:
                pass
        elif e.type == pg.JOYDEVICEREMOVED:
            self.pads.pop(e.instance_id, None)
            self.ps_pads.discard(e.instance_id)
            if self.active_pad == e.instance_id:
                self.active_pad = next(iter(self.pads), None)
            self.axes.clear()
            self.dirty = True
        elif e.type == pg.CONTROLLERBUTTONDOWN:
            self.pad_action({pg.CONTROLLER_BUTTON_A: "go", pg.CONTROLLER_BUTTON_B: "back",
                      pg.CONTROLLER_BUTTON_DPAD_LEFT: "left", pg.CONTROLLER_BUTTON_DPAD_RIGHT: "right",
                      pg.CONTROLLER_BUTTON_DPAD_UP: "up", pg.CONTROLLER_BUTTON_DPAD_DOWN: "down",
                      pg.CONTROLLER_BUTTON_RIGHTSHOULDER: "tab", pg.CONTROLLER_BUTTON_LEFTSHOULDER: "previous",
                      pg.CONTROLLER_BUTTON_X: "favorite", pg.CONTROLLER_BUTTON_Y: "steam",
                      pg.CONTROLLER_BUTTON_START: "tab"}.get(e.button), e)
        elif e.type in (pg.JOYBUTTONDOWN, pg.JOYHATMOTION, pg.JOYAXISMOTION):
            pad = self.pads.get(e.instance_id)
            if e.type == pg.JOYAXISMOTION and e.axis in (0, 1):
                key = (e.instance_id, e.axis)
                if abs(e.value) < .32:
                    self.axes[key] = False
                if abs(e.value) > .65 and not self.axes.get(key):
                    self.axes[key] = True
                    self.act((("left", "right"), ("up", "down"))[e.axis][e.value > 0])
            elif controller and isinstance(pad, controller.Controller):
                return
            elif e.type == pg.JOYBUTTONDOWN:
                self.pad_action({0: "go", 1: "back", 2: "favorite", 3: "steam",
                                 4: "previous", 5: "tab", 7: "tab"}.get(e.button), e)
            elif e.type == pg.JOYHATMOTION:
                x, y = e.value
                if x or y:
                    self.act("left" if x < 0 else "right" if x > 0 else "up" if y > 0 else "down")

    def present(self, tab):
        self.confirm = None
        self.message = ""
        # No Pygame 2.6, um Window temporário pode deixar uma referência
        # inválida nos eventos SDL. Reabra só o vídeo e preserve os controles.
        if not pg.display.get_active() or not pg.key.get_focused():
            self.view.backdrop.cache_clear()
            self.view.cover.cache_clear()
            del self.view
            pg.display.quit()
            self.open_display()
            self.axes.clear()
        self.change_tab(tab)
        self.dirty = True

    def loop(self, initial=0, sock=None):
        self.open_display()
        self.change_tab(initial)
        self.render()
        if self.settings.sounds:
            self.chimes.play("hello")
        if os.getenv("XDG_RUNTIME_DIR") and Path("/run/live/medium").is_dir():
            try:
                (Path(os.environ["XDG_RUNTIME_DIR"]) / "robojon-ready").touch()
            except OSError:
                pass
        minute = int(time.time() // 60)
        while self.running:
            preview = (self.tab == 5 and self.options[self.row] == "wallpaper"
                       and self.settings.wallpaper == "blackhole" and pg.display.get_active())
            timeout = 250 if sock is not None else 500
            event = pg.event.wait(83 if preview else timeout)
            if preview:
                self.dirty = True
            self.event(event)
            target = session.receive(sock)
            if target is not None:
                self.present(target)
            for process in self.external.copy():
                code = process.poll()
                if code is not None:
                    self.external.remove(process)
                    if code:
                        self.message = "Falha ao iniciar. Verifique a instalação do aplicativo."
                        self.dirty = True
            if self.dirty or minute != int(time.time() // 60):
                if minute != int(time.time() // 60):
                    self.battery = system.battery()
                    minute = int(time.time() // 60)
                self.render()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--windowed", action="store_true", help="Iniciar em janela")
    entry = parser.add_mutually_exclusive_group()
    entry.add_argument("--desktop", dest="page", action="store_const", const="desktop", help="Mostrar aplicativos")
    entry.add_argument("--system", dest="page", action="store_const", const="system", help="Mostrar ajustes")
    args = parser.parse_args()
    page = args.page or "games"
    with session.channel(page, args.windowed) as sock:
        if sock == "sent":
            return
        pg.joystick.init()
        if controller:
            controller.init()
        try:
            Menu(args.windowed).loop(session.TABS[page], sock)
        finally:
            pg.quit()


if __name__ == "__main__":
    main()
