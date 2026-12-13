"""Arte da biblioteca a partir dos arquivos dos aplicativos instalados."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pygame as pg

from . import runtime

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


@lru_cache(maxsize=12)
def icon(name, size):
    if name == "steam":
        # Renderiza a marca vetorial em resolução nativa no SDL_image.
        svg = (ASSETS / "steam.svg").read_bytes()
        attrs = f'<svg width="{size}" height="{size}" fill="#ffffff" '
        try:
            return pg.image.load(BytesIO(svg.replace(b"<svg ", attrs.encode(), 1)), "steam.svg")
        except pg.error:
            return None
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
    if game.id.startswith(("steam-", "local-")):
        for path in runtime.custom_covers(game):
            try:
                return pg.image.load(path)
            except (pg.error, OSError):
                continue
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
    badge = icon(game.id, 220 if hero else 83)
    if badge is not None:
        center = (int(width * .74), int(height * .42)) if hero else (width//2, 52)
        canvas.blit(badge, badge.get_rect(center=center))
    return canvas
