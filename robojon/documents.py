"""Documentos locais do LibreOffice, sem criar um segundo histórico."""

from datetime import datetime
import os
from pathlib import Path
import stat
import subprocess
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

EXTENSIONS = {".odt", ".ods", ".odp", ".odg", ".odf", ".doc", ".docx", ".xls",
              ".xlsx", ".ppt", ".pptx", ".rtf", ".txt", ".csv"}
_OOR = "{http://openoffice.org/2001/registry}"
_MAX_XML = 4 * 1024 * 1024


def _readable(path):
    if (not path.is_absolute() or str(path).startswith("//") or not str(path).isprintable()
            or path.suffix.lower() not in EXTENSIONS or ".." in path.parts):
        return False
    try:
        return stat.S_ISREG(path.lstat().st_mode) and os.access(path, os.R_OK)
    except OSError:
        return False


def _history(path):
    # O perfil pode estar parcialmente gravado, ser grande ou estar indisponível.
    if not stat.S_ISREG(path.lstat().st_mode):
        return None
    with path.open("rb") as stream:
        data = stream.read(_MAX_XML + 1)
    if len(data) > _MAX_XML or b"<!DOCTYPE" in data or b"\x00" in data:
        return None
    return ET.fromstring(data)


def _office(root):
    # O ItemList também pode conter registros antigos. Só o OrderList da
    # PickList define os documentos apresentados pelo LibreOffice.
    order = {}
    for item in root.findall("item"):
        key = item.get(_OOR + "path", "")
        if key == "/org.openoffice.Office.Common/History":
            for prop in item.findall("prop"):
                if prop.get(_OOR + "name") == "PickListSize" and prop.findtext("value") == "0":
                    return []
        if not (key.startswith("/org.openoffice.Office.Histories/Histories/")
                and key.endswith("['PickList']/OrderList")):
            continue
        for node in item.findall("node"):
            position = node.get(_OOR + "name", "")
            if not position.isdecimal() or len(position) > 5:
                continue
            for prop in node.findall("prop"):
                if prop.get(_OOR + "name") == "HistoryItemRef":
                    order[int(position)] = prop.findtext("value") or ""
    return [order[index] for index in sorted(order)]


def _xdg(root):
    entries = []
    for item in root.findall("bookmark"):
        if item.find(".//{*}private") is not None:
            continue
        if not any("libreoffice" in app.get("name", "").casefold()
                   for app in item.findall(".//{*}application")):
            continue
        try:
            modified = datetime.fromisoformat(item.get("modified", "")).timestamp()
        except (OSError, ValueError, OverflowError):
            modified = 0
        entries.append((modified, item.get("href", "")))
    return [uri for _, uri in sorted(entries, reverse=True)]


def recent() -> list[Path]:
    """Consulta até cinco locais, sem reexibir o que foi apagado no LibreOffice."""
    config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    data = Path(os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share")
    try:
        # Um perfil existente com lista vazia tem prioridade sobre o histórico GTK.
        try:
            root = _history(config / "libreoffice/4/user/registrymodifications.xcu")
            history = _office
        except FileNotFoundError:
            root = _history(data / "recently-used.xbel")
            history = _xdg
    except (OSError, ET.ParseError, LookupError, ValueError):
        return []
    if root is None:
        return []
    result = []
    for uri in history(root)[:100]:
        if not uri.isprintable() or len(uri) > 16384:
            continue
        try:
            address = urlsplit(uri)
            if (address.scheme != "file" or address.netloc not in ("", "localhost")
                    or address.query or address.fragment):
                continue
            path = Path(unquote(address.path, errors="strict"))
        except ValueError:
            continue
        if path not in result and _readable(path):
            result.append(path)
            if len(result) == 5:
                break
    return result


def launch(path: Path | None) -> subprocess.Popen:
    if path is None:
        if sys.flags.isolated:
            return subprocess.Popen([sys.executable, "-I", "-m", "robojon.documents"])
        # O Python do Debian tem GTK mesmo quando o menu usa o ambiente virtual.
        return subprocess.Popen(["/usr/bin/python3", "-m", "robojon.documents"],
                                cwd=Path(__file__).resolve().parent.parent)
    if not _readable(path):
        raise ValueError("Documento indisponível ou formato incompatível.")
    return subprocess.Popen(["libreoffice", str(path)])


def main():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    dialog = Gtk.FileChooserDialog(title="Abrir documento", action=Gtk.FileChooserAction.OPEN)
    dialog.set_local_only(True)
    dialog.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Abrir", Gtk.ResponseType.OK)
    files = Gtk.FileFilter()
    files.set_name("Documentos do LibreOffice")
    files.add_custom(Gtk.FileFilterFlags.FILENAME,
                     lambda info: bool(info.filename) and Path(info.filename).suffix.lower() in EXTENSIONS)
    dialog.add_filter(files)
    try:
        if dialog.run() == Gtk.ResponseType.OK:
            launch(Path(dialog.get_filename()))
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    finally:
        dialog.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
