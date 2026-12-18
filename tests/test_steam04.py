"""Bibliotecas Steam locais, antigas e atuais, sem executar o cliente."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from robojon import runtime as rt


class SteamTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.native = self.home / "Dados do usuário" / "Steam"
        self.sandbox = self.home / ".var/app" / rt.STEAM / "data/Steam"
        self.active = self.home / "flatpak/app" / rt.STEAM / "current/active/metadata"
        self.enterContext(patch.dict(os.environ, HOME=str(self.home),
                                     XDG_DATA_HOME=str(self.native.parent),
                                     XDG_CONFIG_HOME=str(self.home / "config"),
                                     FLATPAK_USER_DIR=str(self.home / "flatpak"),
                                     FLATPAK_SYSTEM_DIR=str(self.home / "empty")))
        self.launchers = {"steam": "/usr/games/steam", "flatpak": "/usr/bin/flatpak"}
        self.enterContext(patch.object(rt.shutil, "which", side_effect=self.launchers.get))

    def write(self, file, data=""):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(data)
        return file

    def manifest(self, library, appid, name, directory="steamapps"):
        self.write(library / directory / f"appmanifest_{appid}.acf",
                   f'"AppState" {{ "appid" "{appid}" "name" "{name}" "StateFlags" "4" }}')

    def test_external_modern_and_legacy_libraries(self):
        first = self.home / "Disco de jogos"
        second = self.home / 'SSD "Jogos"'
        ignored = self.home / "Biblioteca antiga"
        self.manifest(first, "42", "Órbita", "SteamApps")
        self.manifest(second, "21", r'Jogo \"deluxe\"')
        self.manifest(ignored, "20", "Inativo")
        self.write(self.native / "SteamApps/libraryfolders.vdf",
                   f'"LibraryFolders" {{ "1" "{first}" }}\n// "2" "{ignored}"')
        escaped = str(second).replace('"', r'\"')
        self.write(self.native / "config/libraryfolders.vdf",
                   f'"libraryfolders" {{ "3" {{ "path" "{escaped}" }} "4" {{ "path" "{first}" }} }}')
        self.assertEqual(rt._steam_titles(False), {"42": "Órbita", "21": 'Jogo "deluxe"'})

    def test_two_clients_deduplicate_and_keep_launcher_and_art(self):
        self.write(self.active)
        self.manifest(self.native, "40", "Zebra")
        self.manifest(self.sandbox, "40", "Duplicado")
        external = self.home / "Disco externo"
        self.manifest(external, "20", "Alfa")
        self.write(self.sandbox / "steamapps/libraryfolders.vdf", f'"path" "{external}"')
        cache = "appcache/librarycache"
        native = self.write(self.native / cache / "40_header.jpg")
        sandbox = self.write(self.sandbox / cache / "20/header.jpg")
        self.write(self.native / cache / "20/header.jpg")
        self.write(self.sandbox / cache / "40_header.jpg")
        main, alpha, zebra = rt._steam_games()
        self.assertEqual(main.command, ("/usr/games/steam", "-gamepadui"))
        self.assertEqual(alpha.command, ("/usr/bin/flatpak", "run", rt.STEAM, "steam://rungameid/20"))
        self.assertEqual(zebra.command, ("/usr/games/steam", "steam://rungameid/40"))
        self.assertEqual(zebra.name, "Zebra")
        self.assertEqual(rt.steam_cover(alpha), sandbox)
        self.assertEqual(rt.steam_cover(zebra), native)

    def test_client_must_be_installed(self):
        self.manifest(self.sandbox, "1", "Flatpak")
        self.manifest(self.native, "2", "Nativo")
        self.assertEqual([game.id for game in rt._steam_games()], ["steam", "steam-2"])
        del self.launchers["steam"]
        self.write(self.active)
        self.assertEqual([game.id for game in rt._steam_games()], ["steam", "steam-1"])
        self.assertEqual(rt._steam_launcher(), ("/usr/bin/flatpak", "run", rt.STEAM))

    def test_broken_root_and_unmounted_disk_preserve_other_games(self):
        root = self.home / ".steam/root"
        root.parent.mkdir()
        root.symlink_to(root)
        self.manifest(self.native, "7", "Jogo")
        self.write(self.native / "steamapps/libraryfolders.vdf",
                   f'"path" "{self.home}/desmontado"\n"path" "/inválido\0"\n"path" "relativo"')
        self.assertEqual(rt._steam_titles(False), {"7": "Jogo"})
