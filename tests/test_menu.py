import os
import tempfile
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
from robojon.__main__ import Menu, rt, pg


class MenuTests(unittest.TestCase):
    def setUp(self):
        user = tempfile.TemporaryDirectory()
        self.addCleanup(user.cleanup)
        env = patch.dict(os.environ, XDG_CONFIG_HOME=user.name, HOME=user.name)
        env.start()
        self.addCleanup(env.stop)
        self.app = Menu(True)
        self.app.open_display()
        self.addCleanup(pg.display.quit)

    def test_keyboard_gamepad_and_settings(self):
        menu = self.app
        menu.render()
        self.assertEqual(menu.games[menu.index].id, "orbita")
        menu.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RIGHT))
        self.assertEqual(menu.index, 1)
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_RIGHTSHOULDER))
        menu.render()
        self.assertEqual(menu.tab, 4)
        menu.act("go")
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_A))
        self.assertEqual(rt.load_settings().profile, "low")
        menu.act("down")
        menu.act("go")
        self.assertTrue(rt.load_settings().hud)
        menu.act("back")
        self.assertEqual(menu.tab, 4)
        menu.act("back")
        self.assertEqual(menu.tab, 0)
        self.assertTrue(menu.running)
        menu.act("back")
        self.assertFalse(menu.running)

    def test_personalize_with_controller_and_mouse(self):
        menu = self.app
        for action in ("tab", "down", "down", "go"):
            menu.act(action)
        self.assertEqual(menu.options[menu.row], "theme")
        menu.render()
        initial = menu.view.accent
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_DPAD_LEFT))
        menu.render()
        self.assertNotEqual(menu.view.accent, initial)
        self.assertEqual(rt.load_settings().theme, "solar")
        lunar = next(box for box, action in menu.view.hits if action == ("palette", 2))
        pos = tuple(int(coord * .8) for coord in lunar.center)
        menu.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.assertEqual(Menu(True).settings.theme, "lunar")
        menu.act("back")
        self.assertEqual(menu.options[menu.row], "look")

    def test_menu_sounds_are_optional(self):
        menu = self.app
        self.addCleanup(menu.chimes.close)
        menu.change_tab(5)
        menu.act("down")
        self.assertFalse(menu.chimes.samples)
        menu.act("go")
        self.assertTrue(rt.load_settings().sounds)
        self.assertGreater(menu.chimes.samples["hello"].get_length(), .15)
        menu.act("go")
        self.assertFalse(menu.chimes.samples)
        self.assertFalse(rt.load_settings().sounds)

    def test_no_audio_device(self):
        menu = self.app
        menu.change_tab(5)
        menu.act("down")
        with patch.object(pg.mixer, "init", side_effect=pg.error("no device")):
            menu.act("go")
            menu.act("back")
            menu.render()
        self.assertTrue(menu.running)
        self.assertFalse(menu.chimes.samples)

    def test_boot_frame_in_wide_and_classic_resolution(self):
        from pathlib import Path
        from scripts.smoke import frame_matches
        menu = self.app
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "frame.ppm"
            for w, h in ((1280, 720), (1024, 768)):
                output = pg.Surface((w, h))
                rect = menu.display.get_rect().fit(output.get_rect())

                def matches():
                    path.write_bytes(f"P6\n{w} {h}\n255\n".encode() + pg.image.tobytes(output, "RGB"))
                    return frame_matches(path, False)

                output.fill("white")
                self.assertFalse(matches())
                for tab in (0, 4):
                    menu.change_tab(tab)
                    menu.render()
                    output.blit(pg.transform.smoothscale(menu.display, rect.size), rect)
                    self.assertEqual(matches(), tab == 0)

    def test_mouse_and_large_library(self):
        menu = self.app
        menu.games.extend(rt.Game(str(i), "Jogo número " + str(i), ()) for i in range(100))
        menu.render()
        menu.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(350, 510)))
        self.assertEqual(menu.index, 1)
        menu.act("left")
        menu.act("left")
        menu.render()
        self.assertEqual(menu.index, len(menu.games)-1)
        self.assertIn(("game", menu.index), [action for _, action in menu.view.hits])

    def test_return_after_process_exit_and_missing_binary(self):
        menu = self.app
        menu.games = [rt.Game("test", "Teste", ("/bin/true",))]
        with patch("shutil.which", return_value=None):
            menu.act("go")
            menu.render()
            self.assertFalse(menu.message)
            menu.games = [rt.Game("test", "Teste", ("/missing/path/binary",))]
            menu.act("go")
            menu.render()
            self.assertTrue(menu.message)
            self.assertTrue(pg.display.get_active())

    def test_favorites_change_order_and_survive_restart(self):
        menu = self.app
        menu.act("right")
        picked = menu.games[1].id
        menu.event(pg.event.Event(pg.KEYDOWN, key=pg.K_f))
        self.assertEqual(menu.games[0].id, picked)
        self.assertEqual(menu.index, 0)
        self.assertEqual(Menu(True).games[0].id, picked)
        menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_X))
        self.assertEqual(Menu(True).games[0].id, "orbita")

    def test_power_is_explicit_and_cancelable(self):
        menu = self.app
        menu.act("tab")
        menu.act("up")
        menu.act("go")
        self.assertEqual(menu.tab, 3)
        with patch("robojon.system.power") as power:
            menu.act("up")
            menu.act("go")
            self.assertEqual(menu.confirm, "shutdown")
            menu.render()
            menu.act("back")
            self.assertIsNone(menu.confirm)
            power.assert_not_called()
            menu.act("go")
            menu.act("go")
            power.assert_called_once_with("shutdown")

    def test_devices_and_return_to_library(self):
        menu = self.app
        with patch("robojon.system.network", return_value="Rede local"), \
             patch("robojon.system.volume", return_value=40), \
             patch("robojon.system.change_volume", return_value=35) as adjust:
            menu.act("tab")
            menu.act("down")
            menu.act("go")
            menu.act("left")
            menu.render()
            adjust.assert_called_once_with(-5)
            self.assertEqual(menu.volume, 35)
            menu.act("back")
            self.assertEqual(menu.options[menu.row], "devices")
            menu.act("previous")
            self.assertEqual(menu.tab, 0)

    def test_steam_shortcut_visible_and_keeps_selection(self):
        menu = self.app
        menu.render()
        button = next(box for box, action in menu.view.hits if action[0] == "steam")
        pos = (int(button.centerx*.8), int(button.centery*.8))
        with patch.object(menu, "play") as play:
            menu.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
            menu.event(pg.event.Event(pg.KEYDOWN, key=pg.K_s))
            menu.pads[1] = object()
            menu.ps_pads.add(1)
            menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, instance_id=1, button=pg.CONTROLLER_BUTTON_Y))
            self.assertTrue(menu.playstation)
            menu.render()
            self.assertEqual([c.args[0].id for c in play.call_args_list], ["steam"]*3)
            self.assertEqual(menu.index, 0)
            menu.event(pg.event.Event(pg.JOYDEVICEREMOVED, instance_id=1))
            self.assertFalse(menu.playstation)

    def test_sdl_virtual_controller(self):
        # Exercita eventos SDL reais, inclusive o par JOY/CONTROLLER que não
        # deve disparar o mesmo comando duas vezes. Não abre o cliente Steam.
        from ctypes import CDLL, c_void_p, c_int
        from pygame._sdl2 import controller
        sdl = CDLL(pg.base.__file__)
        sdl.SDL_JoystickOpen.restype = c_void_p
        sdl.SDL_JoystickSetVirtualButton.argtypes = [c_void_p, c_int, c_int]
        sdl.SDL_JoystickClose.argtypes = [c_void_p]
        with patch.dict(os.environ, SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS="1"):
            pg.joystick.init()
            controller.init()
            self.addCleanup(pg.joystick.quit)
            self.addCleanup(controller.quit)
            index = sdl.SDL_JoystickAttachVirtual(1, 6, 16, 1)
            self.assertGreaterEqual(index, 0)
            self.addCleanup(sdl.SDL_JoystickDetachVirtual, index)
            joy = sdl.SDL_JoystickOpen(index)
            self.assertTrue(joy)
            self.addCleanup(sdl.SDL_JoystickClose, joy)
            menu = self.app

            def pump():
                sdl.SDL_JoystickUpdate()
                for e in pg.event.get():
                    menu.event(e)

            def press(button):
                for state in (1, 0):
                    self.assertEqual(sdl.SDL_JoystickSetVirtualButton(joy, button, state), 0)
                    pump()

            with patch.object(menu, "play") as play:
                pump()
                self.assertTrue(controller.is_controller(index))
                press(pg.CONTROLLER_BUTTON_DPAD_RIGHT)
                self.assertEqual(menu.index, 1)
                press(pg.CONTROLLER_BUTTON_B)
                self.assertEqual(menu.index, 0)
                self.assertTrue(menu.running)
                press(pg.CONTROLLER_BUTTON_Y)
                self.assertEqual(play.call_count, 1)
                self.assertEqual(play.call_args.args[0].id, "steam")
                press(pg.CONTROLLER_BUTTON_RIGHTSHOULDER)
                press(pg.CONTROLLER_BUTTON_A)
                self.assertEqual(menu.tab, 1)

    def test_terminal_by_mouse_keyboard_and_controller_menu(self):
        menu = self.app
        menu.render()
        button = next(box for box, action in menu.view.hits if action[0] == "terminal")
        pos = (int(button.centerx*.8), int(button.centery*.8))
        with patch("robojon.system.tool") as tool, patch.object(pg.display, "iconify"):
            menu.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
            menu.event(pg.event.Event(pg.KEYDOWN, key=pg.K_t, mod=pg.KMOD_CTRL | pg.KMOD_ALT))
            menu.act("tab")
            for _ in range(menu.options.index("terminal")):
                menu.act("down")
            menu.event(pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_A))
            self.assertEqual([call.args[0] for call in tool.call_args_list], ["terminal"]*3)
            self.assertTrue(menu.running)
