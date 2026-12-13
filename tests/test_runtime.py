"""Run with python3 -m unittest discover -s tests -p test_runtime.py."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from robojon import runtime as rt


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.config = self.home / "config" / "robojon"
        self.config.mkdir(parents=True)
        env = patch.dict(os.environ, {
            "HOME": tmp.name,
            "PATH": str(self.bin),
            "XDG_CONFIG_HOME": str(self.config.parent),
            "FLATPAK_USER_DIR": str(self.home / "flatpak"),
            "FLATPAK_SYSTEM_DIR": str(self.home / "empty"),
        })
        env.start()
        self.addCleanup(env.stop)
        which = rt.shutil.which
        isolated = patch.object(rt.shutil, "which", lambda p: None if p.startswith("/usr/games/") else which(p))
        isolated.start()
        self.addCleanup(isolated.stop)
        self.hw = rt.Hardware("CPU", 8, 16, (rt.GPU("Radeon", "AMD", "amdgpu", 8),))

    def executable(self, name, script='exec "$@"'):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + script + "\n")
        path.chmod(0o755)
        return str(path)

    def test_detect_hybrid_and_unbound(self):
        db = self.home / "pci.ids"
        db.write_text("1002  AMD\n\t1234  Radeon\n10de  NVIDIA\n\tfedc  GeForce\n8086  Intel\n\t4321  Arc\n")
        for i, (vendor, device, driver) in enumerate([
                ("1002", "1234", "amdgpu"), ("10de", "fedc", "nvidia"),
                ("8086", "4321", "xe"), ("8086", "4321", "")]):
            path = self.home / f"bus/pci/devices/{i}"
            path.mkdir(parents=True)
            (path / "class").write_text("0x030200")
            (path / "vendor").write_text("0x" + vendor)
            (path / "device").write_text("0x" + device)
            if driver:
                (path / "driver").symlink_to(self.home / driver)
            if i == 0:
                (path / "mem_info_vram_total").write_text(str(8 * 2**30))
                card = self.home / "class/drm/card0"
                card.mkdir(parents=True)
                (card / "device").symlink_to(path)
        detected = rt._detect_gpus(self.home, db)
        self.assertEqual([gpu.driver for gpu in detected], ["amdgpu", "nvidia", "xe", ""])
        self.assertEqual(detected[0].vram_gib, 8)
        self.assertEqual(detected[2].name, "Intel Arc")

    def test_profiles_and_override(self):
        for hw, expected in [
            (rt.Hardware("A", 8, 16, ()), "low"),
            (rt.Hardware("B", 2, 16, self.hw.gpus), "low"),
            (rt.Hardware("C", 8, 4, self.hw.gpus), "low"),
            (rt.Hardware("D", 4, 8, self.hw.gpus), "balanced"),
            (rt.Hardware("E", 16, 32, (rt.GPU("Arc", "Intel", "xe"),)), "balanced"),
            (self.hw, "performance"),
        ]:
            self.assertEqual(rt.effective_profile(rt.Settings(), hw), expected)
            self.assertEqual(rt.effective_profile(rt.Settings("performance"), hw), "performance")

    def test_settings_robust_and_persistent(self):
        path = self.config / "settings.json"
        for data in ["", "[]", '{"profile": [], "hud": "yes", "scaling": 1, "theme": [], "sounds": "on"}']:
            path.write_text(data)
            self.assertEqual(rt.load_settings(), rt.Settings())
        custom = rt.Settings("low", True, True)
        rt.save_settings(custom)
        self.assertEqual(rt.load_settings(), custom)
        rt.save_settings(rt.Settings())
        self.assertEqual(rt.load_settings(), rt.Settings())
        self.assertEqual(list(self.config.iterdir()), [path])

    def test_launchers_missing(self):
        with patch.object(rt.shutil, "which", return_value=None):
            games = rt.games()
        self.assertEqual([g.id for g in games], ["steam"])
        for game in games:
            self.assertFalse(game.available)
            with self.assertRaises(ValueError):
                rt.launch(game, rt.Settings(), self.hw)

    def test_native_steam_and_extra_library(self):
        steam = self.executable("steam")
        self.executable("gamemoderun")
        library = self.home / ".steam/steam/steamapps"
        external = self.home / "Disco externo"
        library.mkdir(parents=True)
        (external / "steamapps").mkdir(parents=True)
        (library / "libraryfolders.vdf").write_text(f'"path"  "{external}"\n')

        def acf(directory, appid, name, flags="4"):
            path = directory / f"appmanifest_{appid}.acf"
            path.write_text(f'"AppState"\n{{\n"appid" "{appid}"\n"name" "{name}"\n"StateFlags" "{flags}"\n}}')

        acf(library, "730", "Counter-Strike 2")
        acf(library, "777", "B game")
        acf(library, "999", "Proton Experimental")
        acf(library, "100", "Desinstalado", "1")
        acf(library, "0;exit", "Inválido")
        acf(external / "steamapps", "42", "A game")
        result = rt.games()
        self.assertEqual([g.id for g in result], ["steam", "steam-42", "steam-777", "steam-730"])
        self.assertEqual(result[0].command, (steam, "-gamepadui"))
        self.assertEqual(result[2].command, (steam, "steam://rungameid/777"))
        self.assertEqual(rt._prepare(result[-1], rt.Settings("low"), self.hw)[0],
                         [steam, "steam://rungameid/730"])

    def test_flatpak_does_not_inject_host_wrappers(self):
        flatpak = self.executable("flatpak")
        self.executable("gamemoderun")
        self.executable("mangohud")
        active = self.home / "flatpak/app" / rt.STEAM / "current/active"
        active.mkdir(parents=True)
        (active / "metadata").touch()
        other = rt.games()
        self.assertEqual(other[0].command, (flatpak, "run", rt.STEAM, "-gamepadui"))
        self.assertEqual(rt._prepare(other[0], rt.Settings("low", True), self.hw)[0],
                         [flatpak, "run", rt.STEAM, "-gamepadui"])

    def test_covers_in_both_layouts(self):
        game = rt.Game("steam-42", "Jogo", ("steam",), "steam")
        self.assertIsNone(rt.steam_cover(game))
        cache = self.home / ".local/share/Steam/appcache/librarycache"
        folder = cache / "42"
        folder.mkdir(parents=True)
        # Cabeçalhos JPEG com orientações diferentes.
        (folder / "aaa.jpg").write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08\x02\x00\x01\x00")
        self.assertIsNone(rt.steam_cover(game))
        cover = folder / "bbb.jpg"
        cover.write_bytes(b"\xff\xd8\xff\xc0\x00\x11\x08\x01\x00\x02\x00")
        self.assertEqual(rt.steam_cover(game), cover)
        old = cache / "42_header.jpg"
        old.touch()
        self.assertEqual(rt.steam_cover(game), old)
        self.assertIsNone(rt.steam_cover(rt.Game("local-42", "Jogo", ("game",))))

    def test_gamemode_fallback(self):
        path = "/usr/games/gamemoderun"
        with patch.object(rt.shutil, "which", lambda p: path if p == path else None):
            game = rt.Game("local-demo", "Demo", ("demo",))
            self.assertEqual(rt._prepare(game, rt.Settings(), self.hw)[0], [path, "demo"])

    def test_custom_game_executes_argv_in_correct_cwd_with_wrappers(self):
        for name in ("gamemoderun", "mangohud"):
            self.executable(name)
        marker = "$(touch injected); echo *"
        self.executable("my game", 'printf "%s\\n%s" "$1" "$MANGOHUD_CONFIG" > result')
        (self.config / "games.json").write_text(json.dumps([
            {"id": "demo", "name": "Demo", "command": ["./bin/my game", marker], "cwd": "~"},
            {"id": "missing", "name": "Missing", "command": ["missing"]},
            {"id": "invalid", "name": "Invalid", "command": "bash -c whoami"},
            {"id": "invalid2", "name": "Bad", "command": ["oops\0"]},
            42,
        ]))
        demo, missing = rt._custom_games()
        self.assertEqual(demo.id, "local-demo")
        self.assertFalse(missing.available)
        with rt.launch(demo, rt.Settings("low"), self.hw) as child:
            self.assertEqual(child.wait(timeout=5), 0)
        self.assertEqual((self.home / "result").read_text(), marker + "\nno_display,fps_limit=30")
        self.assertFalse((self.home / "injected").exists())

    def test_scaling_is_optional_and_not_applied_to_launchers(self):
        game = rt.Game("demo", "Demo", ("/bin/true",))
        settings = rt.Settings("balanced", True, True)
        self.assertEqual(rt._prepare(game, settings, self.hw)[0], ["/bin/true"])
        scope = self.executable("gamescope")
        hud = self.executable("mangohud")
        argv, env = rt._prepare(game, settings, self.hw)
        self.assertEqual(argv, [scope, "-f", "-w", "1600", "-h", "900", "-F", "fsr",
                                "-r", "60", "--", hud, "/bin/true"])
        self.assertIn("frametime", env["MANGOHUD_CONFIG"])
        self.assertNotIn("fps_limit", env["MANGOHUD_CONFIG"])
        client = rt.Game("steam", "Steam", ("steam", "-gamepadui"), "steam")
        argv, _ = rt._prepare(client, settings, self.hw)
        self.assertEqual(argv, ["steam", "-gamepadui"])

    def test_cli_preserves_exit_status(self):
        for wrapper in ("gamemoderun", "mangohud"):
            self.executable(wrapper)
        game = self.executable("game", "exit 23")
        completed = subprocess.run([sys.executable, "-m", "robojon.runtime", "run", game], timeout=10)
        self.assertEqual(completed.returncode, 23)


if __name__ == "__main__":
    unittest.main()
