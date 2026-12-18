"""Arte da biblioteca a partir dos arquivos dos aplicativos instalados."""

from functools import lru_cache
from io import BytesIO
import os
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

import pygame as pg

from . import apps, runtime, stores

ASSETS = Path(__file__).with_name("assets")
SHARE = Path("/usr/share")
ICONS = {"terminal": "org.xfce.terminal", "luanti": "luanti",
         "trigger-rally": "trigger-rally", "neverball": "neverball"}
SCREENSHOTS = {"luanti": "luanti/games/minetest_game/screenshot.png",
               "neverball": "games/neverball/shot-medium/title.jpg"}


def _scale(image, size):
    # A SDL pode manter a paleta de 8 bits de um PNG. O smoothscale exige RGB(A).
    if image.get_bitsize() not in (24, 32):
        rgba = pg.Surface(image.get_size(), pg.SRCALPHA)
        rgba.blit(image, (0, 0))
        image = rgba
    return pg.transform.smoothscale(image, size)


def _load_first(paths):
    for path in paths:
        try:
            if path.is_file():
                return pg.image.load(path)
        except (OSError, pg.error):
            continue
    return None


def _store_icons(key):
    # Os exports de um Flatpak podem ainda não estar em XDG_DATA_DIRS.
    roots = apps._roots()
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    for root in (Path(os.getenv("FLATPAK_USER_DIR") or data / "flatpak"),
                 Path(os.getenv("FLATPAK_SYSTEM_DIR") or "/var/lib/flatpak")):
        if root.is_absolute():
            roots.append(root / "exports/share")
    for folder, suffix in apps._icon_dirs(dict.fromkeys(roots)):
        for name in (stores.CLIENTS[key][1], key):
            yield folder / (name + suffix)


def _cached_art(root, folders, slug):
    # Os identificadores vêm dos manifestos locais e não podem definir pastas.
    if not root.is_absolute() or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,239}", slug):
        return
    for folder in folders:
        for suffix in (".jpg", ".png", ".jpeg", ".webp"):
            path = root / folder / (slug + suffix)
            try:
                if path.is_file() and path.resolve().is_relative_to(root.resolve()):
                    yield path
            except (OSError, RuntimeError):
                continue


def _store_art(game, *, badge=False):
    home = Path.home()
    if not badge and re.fullmatch(r"lutris-(flatpak-)?[0-9]+", game.id):
        data = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share")
        if game.id.startswith("lutris-flatpak-"):
            data = home / ".var/app" / stores.CLIENTS["lutris"][1] / "data"
        return _load_first(_cached_art(data / "lutris", ("banners", "coverart"), game.art_slug))
    app = re.fullmatch(r"heroic-(?:gog|legendary)-([A-Za-z0-9][A-Za-z0-9._-]{0,127})", game.id)
    if app:
        config = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
        package = stores.CLIENTS["heroic"][1]
        if package in game.command:
            config = home / ".var/app" / package / "config"
        folders = ("icons",) if badge else ("banners", "covers")
        return _load_first(_cached_art(config / "heroic", folders, app[1]))
    return None


@lru_cache(maxsize=16)
def icon(name, size):
    if name == "steam":
        # Renderiza a marca vetorial em resolução nativa no SDL_image.
        svg = (ASSETS / "steam.svg").read_bytes()
        attrs = f'<svg width="{size}" height="{size}" fill="#ffffff" '
        try:
            return pg.image.load(BytesIO(svg.replace(b"<svg ", attrs.encode(), 1)), "steam.svg")
        except pg.error:
            return None
    if name in stores.CLIENTS:
        image = _load_first(_store_icons(name))
        if image is not None:
            return _scale(image, (size, size))
    if name in ICONS:
        for pixels in (256, 128, 64, 48):
            src = SHARE / f"icons/hicolor/{pixels}x{pixels}/apps/{ICONS[name]}.png"
            if src.is_file():
                try:
                    return _scale(pg.image.load(src), (size, size))
                except (pg.error, OSError):
                    continue
    return None


def screenshot(game):
    custom = _load_first(runtime.custom_covers(game))
    if custom is not None:
        return custom
    if game.kind == "store":
        return _store_art(game)
    try:
        if game.id == "orbita":
            return pg.image.load(ASSETS / "partida.png").subsurface(370, 0, 590, 540)
        if game.id == "trigger-rally":
            with ZipFile(SHARE / "games/trigger-rally/data.zip") as archive:
                shot = archive.read("events/02-alps/mountain/ss.jpg")
                return pg.image.load(BytesIO(shot), "ss.jpg")
        if game.id in SCREENSHOTS:
            return pg.image.load(SHARE / SCREENSHOTS[game.id])
        cover = runtime.steam_cover(game)
        if cover:
            return pg.image.load(cover)
    except (pg.error, OSError, KeyError, BadZipFile):
        pass
    return None


def panel(game, size, hero=False):
    width, height = size
    canvas = pg.Surface(size)
    photo = screenshot(game)
    if photo is not None:
        w, h = photo.get_size()
        source = pg.Rect(0, 0, width, height).fit(photo.get_rect())
        source.center = (w//2, h//2)
        if source.width and source.height:
            canvas.blit(_scale(photo.subsurface(source), size), (0, 0))
    else:
        # Nenhuma capa local disponível. O nome e a cor identificam o bloco.
        for y in range(height):
            light = int(95 * (1 - y/height))
            pg.draw.line(canvas, (12, 35+light, 69+light), (0, y), (width, y))
    pixels = 220 if hero else 83
    badge = icon(game.id, pixels)
    if game.kind == "desktop" and game.desktop_icon:
        image = _load_first([Path(game.desktop_icon)])
        if image is not None:
            badge = _scale(image, (pixels, pixels))
    if game.kind == "store" and photo is None and badge is None:
        image = _store_art(game, badge=True)
        badge = (_scale(image, (pixels, pixels)) if image is not None
                 else icon(game.id.partition("-")[0], pixels))
    if badge is not None:
        center = (int(width * .74), int(height * .42)) if hero else (width//2, 52)
        canvas.blit(badge, badge.get_rect(center=center))
    return canvas
