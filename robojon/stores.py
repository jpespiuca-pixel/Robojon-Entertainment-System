"""Atalhos locais das lojas. Cada cliente continua responsável por abrir seus jogos."""

from contextlib import closing
import json
import os
from pathlib import Path
import re

from . import runtime as rt

CLIENTS = {
    "heroic": ("Heroic Games Launcher", "com.heroicgameslauncher.hgl"),
    "lutris": ("Lutris", "net.lutris.Lutris"),
    "bottles": ("Bottles", "com.usebottles.bottles"),
}


def _title(value) -> str:
    if isinstance(value, str) and len(value) <= 256 and value.isprintable():
        return value.strip()
    return ""


def _heroic(config, command):
    # O Legendary usa um objeto indexado por AppID. O GOG usa uma lista em installed.
    for runner, manifest in (("legendary", "legendaryConfig/legendary/installed.json"),
                             ("gog", "gog_store/installed.json")):
        try:
            data = json.loads(rt._read(config / "heroic" / manifest, 8 * 1024 * 1024))
        except (ValueError, RecursionError):
            continue
        if runner == "gog" and isinstance(data, dict):
            data = data.get("installed")
        if isinstance(data, list):
            rows = ((None, row) for row in data)
        elif isinstance(data, dict):
            rows = data.items()
        else:
            continue
        for key, row in rows:
            if (not isinstance(row, dict) or row.get("is_dlc") or row.get("isDlc")
                    or row.get("installed") is False or row.get("isInstalled") is False):
                continue
            app = row.get("app_name", row.get("appName", key))
            if runner == "gog" and type(app) is int:
                app = str(app)
            pattern = r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}" if runner == "legendary" else r"[0-9]{1,20}"
            name = _title(row.get("title"))
            if (not name or not isinstance(app, str) or not re.fullmatch(pattern, app)
                    or (key is not None and app != key)):
                continue
            uri = f"heroic://launch/{runner}/{app}"
            yield rt.Game(f"heroic-{runner}-{app}", name, (*command, uri), "store")


def _lutris(data, command, flatpak):
    database = data / "lutris/pga.db"
    if not database.is_file():
        return
    # Só carregar o SQLite quando houver uma biblioteca do Lutris neste perfil.
    import sqlite3

    prefix = "lutris-flatpak-" if flatpak else "lutris-"
    try:
        with closing(sqlite3.connect(database.absolute().as_uri() + "?mode=ro",
                                     uri=True, timeout=.05)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='games'").fetchone():
                return
            columns = {column[1] for column in db.execute("PRAGMA table_info(games)")}
            slug_column = "slug" if "slug" in columns else "''"
            query = f"SELECT id, name, {slug_column} FROM games WHERE installed=1"
            if "hidden" in columns:
                query += " AND COALESCE(hidden, 0)=0"
            for app, title, slug in db.execute(query):
                name = _title(title)
                if type(app) is int and app > 0 and name:
                    yield rt.Game(prefix + str(app), name, (*command, f"lutris:rungameid/{app}"),
                                  "store", art_slug=_title(slug))
    except (sqlite3.Error, OSError, UnicodeError):
        return


def games() -> list[rt.Game]:
    """Exibe cada cliente uma vez e consulta os perfis nativo e Flatpak instalados."""
    home = Path.home()
    config = Path(os.getenv("XDG_CONFIG_HOME") or home / ".config")
    data = Path(os.getenv("XDG_DATA_HOME") or home / ".local/share")
    roots = (Path(os.getenv("FLATPAK_USER_DIR") or data / "flatpak"),
             Path(os.getenv("FLATPAK_SYSTEM_DIR") or "/var/lib/flatpak"))
    flatpak = rt.which_tool("flatpak")
    clients, titles = {}, {}
    for key, (name, package) in CLIENTS.items():
        profiles = []
        binary = rt.which_tool(key)
        if binary:
            profiles.append(((binary,), config, data))
        if flatpak and any((root / "app" / package / "current/active/metadata").is_file() for root in roots):
            profile = home / ".var/app" / package
            profiles.append(((flatpak, "run", package), profile / "config", profile / "data"))
        for command, settings, files in profiles:
            clients.setdefault(key, rt.Game(key, name, command, "store"))
            if key == "heroic":
                for game in _heroic(settings, command):
                    titles.setdefault(game.id, game)
            elif key == "lutris":
                for game in _lutris(files, command, package in command):
                    titles.setdefault(game.id, game)
    return [*clients.values(), *sorted(titles.values(), key=lambda game: (game.name.casefold(), game.id))]
