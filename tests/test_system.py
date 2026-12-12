"""Controles locais em ambiente simulado, sem acionar serviços ou energia."""

from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from robojon import system


class SystemTests(unittest.TestCase):
    @patch.object(system, "_query")
    def test_volume(self, query):
        for value, delta, target in [("0.95", 10, 100), ("0.01", -10, 0), ("0.5", -5, 45)]:
            query.side_effect = [f"Volume: {value}", ""]
            self.assertEqual(system.change_volume(delta), target)
            query.assert_called_with("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{target}%")
        query.side_effect = ["Volume: 0.97 [MUTED]", "", ""]
        self.assertEqual(system.change_volume(5), 5)
        query.assert_called_with("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0")
        query.side_effect = ["erro", "Volume: 0.10", None]
        self.assertIsNone(system.change_volume(10))
        self.assertIsNone(system.change_volume(10))

    @patch("robojon.system.subprocess.run")
    def test_failures(self, run):
        run.side_effect = [FileNotFoundError(), subprocess.TimeoutExpired("nmcli", 1)]
        self.assertIsNone(system.volume())
        self.assertEqual(system.network(), "Indisponível")

    @patch.object(system, "_query")
    def test_network(self, query):
        query.return_value = "loopback:lo"
        self.assertEqual(system.network(), "Desconectado")
        query.return_value = "loopback:lo\n802-11-wireless:Casa:Work"
        self.assertEqual(system.network(), "Casa:Work")

    def test_battery(self):
        with tempfile.TemporaryDirectory() as supplies, patch.object(system, "_SUPPLIES", Path(supplies)):
            self.assertIsNone(system.battery())
            for name, scope, capacity in (("mouse", "Device", "19"), ("main", "System", "101")):
                device = Path(supplies) / name
                device.mkdir()
                (device / "type").write_text("Battery\n")
                (device / "scope").write_text(scope)
                (device / "capacity").write_text(capacity)
            self.assertIsNone(system.battery())
            (device / "capacity").write_text("54\n")
            self.assertEqual(system.battery(), 54)

    @patch("robojon.system.shutil.disk_usage")
    def test_free_storage(self, usage):
        usage.return_value.free = 3 * 2**29
        self.assertEqual(system.storage(), "1,5 GiB livres")
        usage.side_effect = OSError()
        self.assertEqual(system.storage(), "Indisponível")

    @patch("robojon.system.subprocess.Popen")
    def test_commands(self, popen):
        with self.assertRaises(ValueError):
            system.power("other")
        with self.assertRaises(ValueError):
            system.tool("other")
        with patch.object(system, "_live", return_value=True), self.assertRaises(ValueError):
            system.tool("update")
        popen.assert_not_called()
        for action, operation in (("shutdown", "poweroff"), ("suspend", "suspend"), ("reboot", "reboot")):
            system.power(action)
            popen.assert_called_with(("systemctl", "--no-block", operation))
        for name in ("audio", "network", "display", "bluetooth"):
            system.tool(name)
            self.assertEqual(len(popen.call_args.args[0]), 1)
        with patch.object(system, "_live", return_value=False):
            system.tool("update")
        command = popen.call_args.args[0]
        self.assertEqual(command[0], "xfce4-terminal")
        self.assertIn("update && sudo /usr/bin/apt upgrade", command[-1])
        self.assertNotIn("-y", command[-1])
