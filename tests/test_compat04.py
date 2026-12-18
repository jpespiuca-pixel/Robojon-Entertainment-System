import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from robojon.__main__ import Menu, apps, library, pg, rt, system


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home, XDG_CONFIG_HOME=home,
                                     XDG_DATA_HOME=home, XDG_DATA_DIRS=home,
                                     XDG_CURRENT_DESKTOP="XFCE"))
        self.home = Path(home)
        self.hw = rt.Hardware("CPU", 8, 16, (rt.GPU("Intel", "Intel", "i915"),
                                             rt.GPU("GeForce", "NVIDIA", "nvidia", 8)))

    def test_navigation_and_saved_preferences(self):
        app = Menu(True)
        app.hw = self.hw
        app.open_display()
        self.addCleanup(pg.display.quit)
        app.change_tab(4)
        app.row = app.options.index("compat")
        app.act("go")
        self.assertEqual(app.options[0], "diagnostics")
        with patch.object(system, "tool") as tool, patch.object(pg.display, "iconify"):
            app.act("go")
            tool.assert_called_once_with("diagnostics")
        for key in ("gpu", "clean", "wined3d"):
            app.act("down")
            self.assertEqual(app.options[app.row], key)
            app.act("right")
            app.render()
        saved = rt.load_settings()
        self.assertEqual(saved.gpu, "nvidia")
        self.assertTrue(saved.clean and saved.wined3d)
        app.act("back")
        self.assertEqual(app.options[app.row], "compat")

    def test_clean_start_and_proton_do_not_wrap_stores(self):
        settings = rt.Settings(hud=True, gpu="nvidia", clean=True, wined3d=True)
        with patch.dict(os.environ, {}, clear=True), patch.object(rt, "which_tool", return_value="/bin/tool"):
            command, env = rt._prepare(rt.Game("cli", "CLI", ("proton", "a b")), settings, self.hw)
            self.assertEqual(command, ["proton", "a b"])
            self.assertEqual(env["PROTON_USE_WINED3D"], "1")
            self.assertEqual(env["__NV_PRIME_RENDER_OFFLOAD"], "1")
            for kind in ("steam", "store", "desktop"):
                game = rt.Game("id", "Teste", ("launcher",), kind)
                self.assertEqual(rt._prepare(game, settings, self.hw), (["launcher"], {}))

    def test_xdg_games_only_and_no_script_interpretation(self):
        folder = self.home / "applications"
        folder.mkdir()
        for name, category in (("jogo local", "Game"), ("trabalho", "Office"), ("lutris", "Game")):
            (folder / f"{name}.desktop").write_text(
                f"[Desktop Entry]\nType=Application\nName={name}\nExec=/bin/true %U\nCategories={category};\n")
        self.assertEqual([app.name for app in apps.list_apps(games_only=True)], ["jogo local"])
        with patch.object(rt, "which_tool", side_effect=lambda name: "/usr/bin/gio" if name == "gio" else None):
            entries = [game for game in library(True) if game.kind == "desktop"]
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].command, ("/usr/bin/gio", "launch", str(folder / "jogo local.desktop")))

    def test_live_never_starts_wine_setup(self):
        app = Menu(True)
        app.live = True
        app.change_tab(7)
        app.row = app.options.index("wine")
        with patch.object(system, "tool") as tool:
            app.act("go")
            tool.assert_not_called()
            self.assertIn("disco", app.message)
