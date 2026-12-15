import os
import tempfile
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
from robojon.__main__ import Menu, pg, session


class PresentTests(unittest.TestCase):
    def setUp(self):
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=home, XDG_CONFIG_HOME=home, XDG_RUNTIME_DIR=home))
        self.menu = Menu(False)
        self.menu.open_display()
        self.addCleanup(pg.display.quit)
        self.menu.render()

    def test_first_request_restores_minimized_launcher(self):
        menu = self.menu
        menu.act("right")
        selected = menu.index
        menu.change_tab(6)
        menu.act("windows")
        menu.axes[(2, 0)] = True
        old_view = menu.view
        # O xfsettingsd acrescenta a tela padrão ao DISPLAY ao executar Super+Espaço.
        with patch.dict(os.environ, DISPLAY=":0"), session.channel("games") as sock:
            with patch.dict(os.environ, DISPLAY=":0.0"), session.channel("games") as result:
                self.assertEqual(result, "sent")
            with patch.dict(os.environ, DISPLAY=":0.1"), session.channel("games") as other:
                self.assertNotEqual(other, "sent")
            # O driver dummy não implementa a minimização do gerenciador de janelas.
            with patch.object(pg.display, "get_active", return_value=False):
                menu.present(session.receive(sock))
            self.assertIsNone(session.receive(sock))
        self.assertIsNot(menu.view, old_view)
        self.assertEqual(menu.tab, 0)
        self.assertEqual(menu.index, selected)
        self.assertEqual(menu.axes, {})
        self.assertTrue(menu.dirty)
        menu.render()
        for event in pg.event.get():
            menu.event(event)
        self.assertTrue(menu.running)
        self.assertTrue(pg.display.get_active())

    def test_unfocused_window_is_reopened_but_focused_one_is_reused(self):
        menu = self.menu
        with patch.object(pg.key, "get_focused", side_effect=[False, True]):
            old_view = menu.view
            menu.present(4)
            self.assertIsNot(menu.view, old_view)
            self.assertEqual(menu.tab, 4)
            menu.render()
            current = menu.view
            menu.confirm = "shutdown"
            menu.message = "Aviso"
            menu.present(0)
            self.assertIs(menu.view, current)
            self.assertEqual(menu.tab, 0)
            self.assertIsNone(menu.confirm)
            self.assertEqual(menu.message, "")
            self.assertTrue(menu.dirty)
