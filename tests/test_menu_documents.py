from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from robojon.__main__ import Menu, apps, documents, pg, session
from scripts.smoke import frame_matches


class DocumentMenuTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home, XDG_CONFIG_HOME=home, XDG_DATA_HOME=home))
        self.base = Path(home)
        self.app = Menu(True)
        self.app.open_display()
        self.addCleanup(pg.display.quit)
        self.writer = apps.App("libreoffice-writer.desktop", "Writer")
        self.recent = [self.base / "Registro da partida.ods"]
        self.enterContext(patch.object(apps, "list_apps", return_value=[self.writer]))
        self.history = self.enterContext(patch.object(documents, "recent", return_value=self.recent))
        self.launch = self.enterContext(patch.object(documents, "launch"))
        self.enterContext(patch.object(pg.display, "iconify"))

    def test_docs_are_on_demand_and_navigable(self):
        menu = self.app
        menu.act("apps")
        menu.render()
        self.history.assert_not_called()
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_LEFTSTICK))
        self.assertEqual(menu.tab, session.TABS["documents"])
        menu.act("right")
        menu.render()
        menu.act("go")
        self.launch.assert_called_once_with(self.recent[0])
        menu.act("left")
        menu.act("down")
        with patch.object(apps, "launch") as launch:
            menu.act("go")
            launch.assert_called_once_with(self.writer)
        menu.act("back")
        self.assertEqual(menu.tab, 6)
        self.assertFalse(menu.recent)

    def test_empty_state_keyboard_and_click(self):
        self.history.return_value = []
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_o))
        self.app.act("right")
        self.app.render()
        self.assertEqual(self.app.row, 0)
        area = next(rect for rect, action in self.app.view.hits if action == ("document", 0))
        pos = tuple(round(v * .8) for v in area.center)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.launch.assert_called_once_with(None)
        self.app.act("tab")
        self.assertEqual(self.app.tab, 0)

    def test_vm_document_screen_check(self):
        for tab in (0, 4, 6, 8):
            self.app.change_tab(tab)
            self.app.render()
            frame = self.base / "frame.ppm"
            frame.write_bytes(b"P6\n1152 648\n255\n" + pg.image.tobytes(self.app.display, "RGB"))
            self.assertEqual(frame_matches(frame, tab="documents"), tab == 8)
