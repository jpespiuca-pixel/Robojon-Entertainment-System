from io import BytesIO
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

os.environ["SDL_VIDEODRIVER"] = "dummy"
from robojon.__main__ import Menu, pg, rt, session
from robojon.ui import ASSETS


class WallpaperTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home, XDG_CONFIG_HOME=home, XDG_RUNTIME_DIR=home))
        self.home = Path(home)

    def test_loop_is_complete(self):
        with ZipFile(ASSETS / "horizonte.zip") as archive:
            self.assertEqual(archive.namelist(), [f"{n:03}.jpg" for n in range(120)])
            self.assertIsNone(archive.testzip())
            self.assertEqual(len({info.CRC for info in archive.infolist()}), 120)
            for name in ("000.jpg", "059.jpg", "119.jpg"):
                frame = pg.image.load(BytesIO(archive.read(name)), name)
                self.assertEqual(frame.get_size(), (1440, 810))

    def test_controller_preview_and_preference(self):
        menu = Menu(True)
        menu.open_display()
        self.addCleanup(pg.display.quit)
        menu.change_tab(5)
        menu.act("up")
        self.assertEqual(menu.options[menu.row], "wallpaper")

        def preview(second):
            with patch("robojon.ui.time.monotonic", return_value=second):
                menu.render()
            return pg.image.tobytes(menu.view.canvas.subsurface((780, 225, 576, 324)), "RGB")

        self.assertNotEqual(preview(0), preview(1))
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_DPAD_RIGHT))
        self.assertEqual(rt.load_settings().wallpaper, "still")
        self.assertEqual(preview(0), preview(1))
        menu.act("right")
        self.assertEqual(Menu(True).settings.wallpaper, "orbita")
        menu.act("right")
        self.assertEqual(rt.load_settings().wallpaper, "blackhole")
        menu.act("left")
        self.assertEqual(rt.load_settings().wallpaper, "orbita")

    def test_invalid_preference(self):
        rt.save_settings(rt.Settings(theme="coral", wallpaper="../outro"))
        self.assertEqual(rt.load_settings(), rt.Settings(theme="coral"))

    def test_native_game_failure_resumes_wallpaper(self):
        marker = self.home / "robojon-playing"
        with self.assertRaises(FileNotFoundError), session.playing():
            self.assertEqual(marker.read_text(), str(os.getpid()))
            raise FileNotFoundError
        self.assertFalse(marker.exists())
