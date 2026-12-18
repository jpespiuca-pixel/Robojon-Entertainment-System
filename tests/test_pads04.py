import ctypes
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from robojon.__main__ import Menu, controller, init_pads, pg


class PadTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, HOME=folder, XDG_CONFIG_HOME=folder))
        self.menu = Menu(True)
        self.act = self.enterContext(patch.object(self.menu, "act"))

    def send(self, event, instance=7, **kwargs):
        self.menu.event(pg.event.Event(event, instance_id=instance, **kwargs))

    def actions(self):
        return [c.args[0] for c in self.act.call_args_list]

    def test_normalized_stick_ignores_physical_axis_and_hat(self):
        self.menu.pads[7] = Mock(spec=controller.Controller)
        self.send(pg.JOYAXISMOTION, axis=0, value=-.9)
        self.send(pg.JOYHATMOTION, value=(0, -1))
        self.send(pg.JOYBUTTONDOWN, button=2)
        for value in (8000, 25000, 32000, 15000, 31000, -31000, 0, -32000):
            self.send(pg.CONTROLLERAXISMOTION, axis=pg.CONTROLLER_AXIS_LEFTX, value=value)
        self.send(pg.CONTROLLERAXISMOTION, axis=pg.CONTROLLER_AXIS_RIGHTX, value=32000)
        self.send(pg.CONTROLLERAXISMOTION, axis=pg.CONTROLLER_AXIS_LEFTY, value=-32768)
        self.send(pg.CONTROLLERBUTTONDOWN, button=pg.CONTROLLER_BUTTON_BACK)
        self.assertEqual(self.actions(), ["right", "left", "left", "up", "back"])

    def test_generic_pad_and_hotplug(self):
        self.menu.pads.update({7: object(), 8: object()})
        self.menu.ps_pads.add(7)
        self.send(pg.JOYAXISMOTION, axis=1, value=.9)
        self.assertTrue(self.menu.playstation)
        self.send(pg.JOYHATMOTION, 8, value=(-1, 0))
        self.assertFalse(self.menu.playstation)
        self.send(pg.JOYHATMOTION, 8, value=(0, 0))
        self.send(pg.JOYBUTTONDOWN, 8, button=6)
        self.send(pg.JOYAXISMOTION, 8, axis=0, value=-1)
        self.send(pg.CONTROLLERDEVICEREMOVED, 8)
        self.send(pg.JOYDEVICEREMOVED, 8)
        self.assertTrue(self.menu.playstation)
        self.assertEqual(self.menu.axes, {(7, 1): 1})
        self.send(pg.JOYAXISMOTION, axis=1, value=.95)
        self.send(pg.JOYBUTTONDOWN, 8, button=0)
        self.send(pg.CONTROLLERBUTTONDOWN, 8, button=pg.CONTROLLER_BUTTON_A)
        self.assertEqual(self.actions(), ["down", "left", "back", "left"])

    def test_connect_fallback_and_keyboard(self):
        stick = Mock()
        stick.get_instance_id.return_value = 8
        stick.get_name.return_value = "Wireless Controller"
        stick.get_guid.return_value = "030000004c050000c405000011810000"
        with patch.object(pg.joystick, "Joystick", return_value=stick), \
             patch.object(controller, "get_init", return_value=True), \
             patch.object(controller, "is_controller", side_effect=pg.error("offline")):
            self.menu.connect_pad(1)
        self.assertTrue(self.menu.playstation)
        self.assertIs(self.menu.pads[8], stick)
        self.send(pg.JOYDEVICEREMOVED, 8)
        with patch.object(pg.joystick, "Joystick", side_effect=pg.error("offline")):
            self.menu.connect_pad(1)
        self.send(pg.KEYDOWN, key=pg.K_LEFT, mod=0)
        self.assertFalse(self.menu.pads)
        self.assertEqual(self.actions(), ["left"])


class MappingTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=folder))
        self.hint = "SDL_GAMECONTROLLERCONFIG_FILE"
        os.environ.pop(self.hint, None)
        self.path = Path(folder) / "robojon" / "gamecontrollerdb.txt"
        self.path.parent.mkdir()

    def test_file_type_size_and_priority(self):
        with patch.object(pg.joystick, "init", side_effect=pg.error("offline")):
            init_pads()
            self.assertNotIn(self.hint, os.environ)
            with self.path.open("wb") as f:
                f.truncate(4 * 1024 * 1024 + 1)
            init_pads()
            self.assertNotIn(self.hint, os.environ)
            self.path.unlink()
            self.path.symlink_to("/dev/null")
            init_pads()
            self.assertNotIn(self.hint, os.environ)
            self.path.unlink()
            self.path.write_text("mapping")
            os.environ[self.hint] = "/other/file"
            init_pads()
            self.assertEqual(os.environ[self.hint], "/other/file")

    def test_sdl_reads_linux_guid(self):
        class Guid(ctypes.Structure):
            _fields_ = [("data", ctypes.c_ubyte * 16)]

        guid = "03000000508000003012000000000000"
        self.path.write_text(f"{guid},Robojon Test,a:b4,b:b5,leftx:a2,platform:Linux,\n")
        self.addCleanup(pg.joystick.quit)
        self.addCleanup(controller.quit)
        init_pads()
        lib = ctypes.CDLL(pg.base.__file__)
        lib.SDL_GameControllerMappingForGUID.argtypes = [Guid]
        lib.SDL_GameControllerMappingForGUID.restype = ctypes.c_void_p
        lib.SDL_free.argtypes = [ctypes.c_void_p]
        lib.SDL_free.restype = None
        mapping = lib.SDL_GameControllerMappingForGUID(Guid.from_buffer_copy(bytes.fromhex(guid)))
        self.assertTrue(mapping)
        self.addCleanup(lib.SDL_free, mapping)
        self.assertIn(b"a:b4,b:b5,leftx:a2,", ctypes.string_at(mapping))
