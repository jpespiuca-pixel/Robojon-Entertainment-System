"""Catálogo de aplicativos da sessão. O GIO interpreta os campos Exec."""

from configparser import ConfigParser, Error as ConfigError
from dataclasses import dataclass
import os
from pathlib import Path
import shlex
import shutil
import subprocess

try:
    from gi.repository import Gio, GLib
except ImportError:  # Ambientes virtuais podem não enxergar o python3-gi do Debian.
    Gio = None


@dataclass(frozen=True)
class App:
    id: str
    name: str
    icon: str | None = None
    filename: str = ""


# Os atalhos genéricos do Xfce duplicam o navegador, o terminal e o Thunar.
_FIRST = {
    "firefox-esr.desktop": (0, "Firefox ESR"),
    "firefox.desktop": (0, "Firefox"),
    "thunar.desktop": (1, "Arquivos"),
    "xfce4-terminal.desktop": (2, "Terminal"),
    "libreoffice-writer.desktop": (3, "LibreOffice Writer"),
    "libreoffice-calc.desktop": (4, "LibreOffice Calc"),
    "libreoffice-impress.desktop": (5, "LibreOffice Impress"),
    "xfce-settings-manager.desktop": (6, "Ajustes"),
    "org.xfce.mousepad.desktop": (7, "Editor de texto"),
    "mousepad.desktop": (7, "Editor de texto"),
    "org.xfce.ristretto.desktop": (8, "Imagens"),
    "ristretto.desktop": (8, "Imagens"),
    "xfce4-taskmanager.desktop": (9, "Tarefas"),
    "org.xfce.taskmanager.desktop": (9, "Tarefas"),
    "blueman-manager.desktop": (10, "Bluetooth"),
    "nm-connection-editor.desktop": (11, "Redes"),
    "xfce4-appfinder.desktop": (12, "Buscar apps"),
}
_SKIP = {
    "robojon", "robojon-panel", "steam", "com.valvesoftware.steam", "luanti", "net.minetest.minetest",
    "trigger-rally", "neverball", "org.neverball.neverball", "calamares", "install-debian",
    "calamares-install-debian", "thunar-bulk-rename", "xfce4-about", "xfce4-session-logout",
    "exo-open", "xfce4-panel", "panel-preferences",
}
_SECONDARY = {"X-XFCE-SettingsDialog", "X-Xfce-Toplevel", "DesktopSettings"}


def _roots():
    home = os.getenv("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    system = os.getenv("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [Path(path) for path in dict.fromkeys([home, *system.split(":")]) if path.startswith("/")]


def _icon_dirs(roots):
    # Sondar os diretórios uma vez por atualização, sem varrer temas inteiros.
    for root in roots:
        for size in ("128x128", "256x256", "96x96", "64x64", "scalable", "48x48", "32x32", "512x512"):
            folder = root / "icons/hicolor" / size / "apps"
            if folder.is_dir():
                yield folder, ".svg" if size == "scalable" else ".png"
        for suffix in (".png", ".svg"):
            yield root / "pixmaps", suffix


def _icon(name, dirs):
    if not name:
        return None
    path = Path(name)
    if path.is_absolute():
        return name if path.suffix.lower() in (".png", ".svg") and path.is_file() else None
    if path.name != name:
        return None
    for folder, suffix in dirs:
        candidate = folder / (name if name.endswith(suffix) else name + suffix)
        if candidate.is_file():
            return str(candidate)
    return None


def _read_entry(path, desktops):
    if Gio is not None:
        try:
            info = Gio.DesktopAppInfo.new_from_filename(str(path))
            if (info is None or info.get_is_hidden() or info.get_nodisplay()
                    or not any(info.get_show_in(d) for d in desktops)):
                return None
            return info.get_name(), info.get_string("Icon"), info.get_categories(), info.get_executable()
        except (GLib.Error, TypeError, UnicodeError):
            return None  # PyGObject levanta TypeError para um arquivo inválido.

    # Sem o binding, ler apenas os metadados. A execução continua a cargo do GIO.
    config = ConfigParser(interpolation=None, strict=False)
    try:
        config.read(path, encoding="utf-8")
        entry = config["Desktop Entry"]
        if (entry.get("Type") != "Application" or entry.getboolean("Hidden", False)
                or entry.getboolean("NoDisplay", False)
                or ("OnlyShowIn" in entry and desktops.isdisjoint(entry["OnlyShowIn"].split(";")))
                or not desktops.isdisjoint(entry.get("NotShowIn", "").split(";"))):
            return None
        program = shlex.split(entry["Exec"])[0]
        if not shutil.which(entry.get("TryExec", program)):
            return None
        name = entry.get("Name[pt_BR]") or entry.get("Name[pt]") or entry["Name"]
        return name, entry.get("Icon"), entry.get("Categories"), program
    except (ConfigError, ValueError, KeyError, IndexError):
        return None


def list_apps(*, games_only=False) -> list[App]:
    """Respeita a precedência do XDG, inclusive quando o usuário oculta uma entrada."""
    roots = _roots()
    dirs = list(_icon_dirs(roots))
    desktops = set((os.getenv("XDG_CURRENT_DESKTOP") or "XFCE").split(":"))
    seen = set()
    apps = []
    for root in roots:
        folder = root / "applications"
        for path in folder.rglob("*.desktop"):
            app_id = "-".join(path.relative_to(folder).parts)
            if app_id in seen or not path.is_file():
                continue
            seen.add(app_id)
            entry = _read_entry(path, desktops)
            if not entry:
                continue
            name, icon, categories, program = entry
            if not name or not name.isprintable():
                continue
            if app_id in _FIRST:
                name = _FIRST[app_id][1]
            elif (app_id[:-8].lower() in _SKIP or Path(program or "").name.lower() in _SKIP
                  or app_id.startswith("steam_app_")
                  or _SECONDARY.intersection((categories or "").split(";"))):
                continue
            if games_only:
                if "Game" not in (categories or "").split(";"):
                    continue
                # Jogos da Steam e das lojas já têm atalhos específicos.
                excluded = {"lutris", "heroic", "bottles", "net.lutris.lutris",
                            "com.heroicgameslauncher.hgl", "com.usebottles.bottles",
                            "net.minetest.luanti", "org.luanti.luanti", "org.neverball.neverball"}
                if (app_id[:-8].lower() in excluded or Path(program or "").name.lower() in excluded
                        or app_id.lower().startswith(("lutris-", "heroic-", "steam_app_"))):
                    continue
            image = _icon(icon, dirs)
            if app_id == "thunar.desktop":
                folder_icon = root / "icons/Adwaita/scalable/places/folder.svg"
                if folder_icon.is_file():
                    image = str(folder_icon)
            apps.append(App(app_id, name, image, str(path)))
    return sorted(apps, key=lambda a: (_FIRST.get(a.id, (len(_FIRST),))[0], a.name.casefold(), a.id))


def launch(app: App) -> None:
    """Abre a entrada original com argumentos, aspas e códigos de campo do GIO."""
    path = Path(app.filename)
    if not path.is_absolute() or path.suffix != ".desktop" or not path.is_file():
        raise OSError("Aplicativo indisponível. Atualize a biblioteca.")
    if Gio is not None:
        try:
            info = Gio.DesktopAppInfo.new_from_filename(app.filename)
            if info is not None and info.launch([], None):
                return
        except (GLib.Error, TypeError) as error:
            raise OSError(f"Falha ao abrir {app.name}.") from error
    elif subprocess.run(["gio", "launch", app.filename]).returncode == 0:
        return
    raise OSError(f"Falha ao abrir {app.name}.")
