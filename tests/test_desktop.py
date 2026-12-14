import os
from pathlib import Path
import socket
import tempfile
from unittest import TestCase
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from robojon import apps, session
from robojon.__main__ import Menu, pg
from scripts.smoke import frame_matches


class DesktopTests(TestCase):
    def setUp(self):
        user = tempfile.TemporaryDirectory()
        self.addCleanup(user.cleanup)
        self.folder = Path(user.name)
        env = patch.dict(os.environ, HOME=user.name, XDG_CONFIG_HOME=user.name,
                         XDG_RUNTIME_DIR=user.name, DISPLAY=":test")
        env.start()
        self.addCleanup(env.stop)
        self.entries = [apps.App(str(i), f"Aplicativo {i}") for i in range(19)]
        catalog = patch.object(apps, "list_apps", return_value=self.entries)
        catalog.start()
        self.addCleanup(catalog.stop)
        self.menu = Menu(True)
        self.menu.open_display()
        self.addCleanup(pg.display.quit)

    def click(self, action, key):
        self.menu.render()
        area = next(rect for rect, hit in self.menu.view.hits if hit == (action, key))
        pos = tuple(round(coord * .8) for coord in area.center)
        self.menu.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))

    def test_quick_access_and_apps(self):
        menu = self.menu
        menu.act("tab")
        self.click("quick", "volume")
        self.assertEqual(menu.options[menu.row], "volume")
        menu.act("back")
        self.click("quick", "wifi")
        self.assertEqual(menu.options[menu.row], "wifi")
        menu.act("back")
        menu.act("tab")
        self.assertEqual(menu.tab, 6)
        with patch.object(apps, "launch") as launch, patch.object(pg.display, "iconify") as minimize:
            self.click("app", 2)
            launch.assert_called_once_with(self.entries[2])
            minimize.assert_called_once()
            menu.act("favorite")
            self.assertEqual(minimize.call_count, 2)
        menu.act("tab")
        self.assertEqual(menu.tab, 0)

    def test_gamepad_wrap_and_partial_last_page(self):
        menu = self.menu
        for button in (pg.CONTROLLER_BUTTON_LEFTSHOULDER, pg.CONTROLLER_BUTTON_DPAD_LEFT):
            menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=button))
        menu.render()
        self.assertEqual(menu.tab, 6)
        self.assertEqual(menu.cursor, 18)
        self.assertIn(("app", 18), [hit for rect, hit in menu.view.hits])
        self.click("page", -1)
        self.assertEqual(menu.cursor, 3)
        menu.act("down")
        self.assertEqual(menu.cursor, 8)
        with patch.object(apps, "launch", side_effect=OSError("Não encontrado")):
            menu.act("go")
        self.assertIn("Não encontrado", menu.message)
        self.assertTrue(menu.running)

    def test_no_apps_and_keyboard(self):
        self.entries.clear()
        self.menu.event(pg.event.Event(pg.KEYDOWN, key=pg.K_d))
        self.menu.act("right")
        self.menu.act("go")
        self.menu.render()
        self.assertEqual(self.menu.tab, 6)
        self.menu.act("back")
        self.assertEqual(self.menu.tab, 0)

    def test_frame_detection(self):
        ppm = self.folder / "screen.ppm"
        for tab, expected in [(4, "system"), (6, "desktop")]:
            self.menu.change_tab(tab)
            self.menu.render()
            screen = self.menu.display
            ppm.write_bytes(b"P6\n1152 648\n255\n" + pg.image.tobytes(screen, "RGB"))
            self.assertTrue(frame_matches(ppm, tab=expected))
            self.assertFalse(frame_matches(ppm, tab="games"))

    def test_reuses_menu_and_limits_messages(self):
        with session.channel("games") as sock:
            self.assertIsInstance(sock, socket.socket)
            for request in ("desktop", "system", "games", "shutdown"):
                with session.channel(request) as result:
                    self.assertEqual(result, "sent")
                self.assertEqual(session.receive(sock), session.TABS.get(request))
            self.assertIsNone(session.receive(sock))
        self.assertFalse(list(self.folder.glob("*.sock")))

    def test_session_respects_windowed_and_files(self):
        with session.channel("games", windowed=True) as sock:
            self.assertIsNone(sock)
        path = self.folder / "robojon-:test.sock"
        path.write_text("preservar")
        with session.channel("games") as sock:
            self.assertIsNone(sock)
        self.assertEqual(path.read_text(), "preservar")
