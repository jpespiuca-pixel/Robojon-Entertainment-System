"""Os manifestos das lojas fornecem somente nomes e identificadores."""

import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from robojon import stores


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix="disco de jogos ")))
        self.config = self.home / "config"
        self.data = self.home / "dados"
        self.enterContext(patch.dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.config),
                                     XDG_DATA_HOME=str(self.data), FLATPAK_USER_DIR=str(self.home / "user"),
                                     FLATPAK_SYSTEM_DIR=str(self.home / "system")))
        self.tools = {}
        self.enterContext(patch.object(stores.rt, "which_tool", side_effect=self.tools.get))

    def flatpak(self, key, root="user"):
        package = stores.CLIENTS[key][1]
        active = self.home / root / "app" / package / "current/active"
        active.mkdir(parents=True)
        (active / "metadata").touch()
        self.tools["flatpak"] = "/usr/bin/flatpak"
        return self.home / ".var/app" / package

    def write_json(self, config, filename, records):
        path = config / "heroic" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(records))

    def lutris_db(self, data):
        path = data / "lutris/pga.db"
        path.parent.mkdir(parents=True)
        db = sqlite3.connect(path)
        with db:
            db.execute("CREATE TABLE games(id, name, installed, hidden)")
            db.executemany("INSERT INTO games VALUES (?, ?, ?, ?)", [
                (42, "Título ★", 1, 0), (2, "Removido", 0, 0), (3, "Oculto", 1, 1),
                ("4 --debug", "ID inválido", 1, 0), (-1, "Negativo", 1, 0),
                (6, "Nome\0inválido", 1, 0),
            ])
        db.close()
        return path

    def test_uninstalled_clients_are_not_shown(self):
        self.lutris_db(self.data)
        self.flatpak("heroic")
        self.tools.clear()
        self.assertEqual(stores.games(), [])
        self.tools["flatpak"] = "/usr/bin/flatpak"
        self.assertEqual([g.id for g in stores.games()], ["heroic"])

    def test_native_and_flatpak_clients(self):
        self.flatpak("bottles", "system")
        self.flatpak("lutris")
        self.tools.update(heroic="/bin/heroic", lutris="/bin/lutris")
        result = stores.games()
        self.assertEqual([g.id for g in result], ["heroic", "lutris", "bottles"])
        self.assertEqual(result[1].command, ("/bin/lutris",))
        self.assertEqual(result[2].command, ("/usr/bin/flatpak", "run", "com.usebottles.bottles"))
        self.assertTrue(all(g.available and g.kind == "store" for g in result))

    def test_heroic_launch_by_validated_id_only(self):
        self.tools["heroic"] = "/opt/Heroic Game/heroic"
        profile = self.flatpak("heroic")
        manifest = "legendaryConfig/legendary/installed.json"
        record = {"app_name": "Epic.Name_A-1", "title": "Árvore", "executable": "--untrusted"}
        self.write_json(self.config, manifest, {
            "Epic.Name_A-1": record,
            "Other": record,
            "Dlc": {"title": "Complemento", "is_dlc": True},
            "Old": {"title": "Removido", "isInstalled": False},
            "../../exe": {"title": "Arquivo"},
            "abc?args=foo": {"title": "Args"},
            "X": {"title": "Invisível\n"},
            "Y": {"app_name": [], "title": "Inválido"},
        })
        self.write_json(profile / "config", manifest, {"Epic.Name_A-1": record})
        self.write_json(profile / "config", "gog_store/installed.json", {"installed": [
            {"appName": "1034", "title": "Outra aventura", "command": "sh"},
            {"app_name": "42;echo", "title": "Inválido"},
            {"appName": 10, "title": None}, False,
        ]})
        launcher, gog, epic = stores.games()
        self.assertEqual(launcher.id, "heroic")
        self.assertEqual(gog.id, "heroic-gog-1034")
        self.assertEqual(gog.command, ("/usr/bin/flatpak", "run", "com.heroicgameslauncher.hgl",
                                       "heroic://launch/gog/1034"))
        self.assertEqual(epic.command, (self.tools["heroic"], "heroic://launch/legendary/Epic.Name_A-1"))
        self.assertEqual(epic.id, "heroic-legendary-Epic.Name_A-1")

    def test_lutris_separates_databases_and_filters_hidden_entries(self):
        self.tools["lutris"] = "/bin/lutris"
        profile = self.flatpak("lutris")
        db = self.lutris_db(self.data)
        original = db.read_bytes()
        self.lutris_db(profile / "data")
        launcher, native, sandbox = stores.games()
        self.assertEqual([launcher.id, native.id, sandbox.id], ["lutris", "lutris-42", "lutris-flatpak-42"])
        self.assertEqual(native.command, ("/bin/lutris", "lutris:rungameid/42"))
        self.assertEqual(sandbox.command, ("/usr/bin/flatpak", "run", "net.lutris.Lutris",
                                           "lutris:rungameid/42"))
        self.assertEqual(db.read_bytes(), original)

    def test_broken_manifests_keep_client_shortcuts(self):
        self.tools.update(heroic="/bin/heroic", lutris="/bin/lutris")
        db = self.lutris_db(self.data)
        db.write_bytes(b"not sqlite")
        path = self.config / "heroic/gog_store/installed.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"{")
        self.assertEqual([game.id for game in stores.games()], ["heroic", "lutris"])
