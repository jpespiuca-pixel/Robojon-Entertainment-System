"""Usa executáveis fictícios e substitui APT, sudo e execve nos testes."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from robojon import runtime, wine


class WineTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, XDG_CONFIG_HOME=str(self.home),
                                     XDG_DATA_HOME=str(self.home / "Dados do jogador")))
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))
        self.user = self.enterContext(patch("os.geteuid", return_value=1000))
        self.package = self.enterContext(patch("subprocess.run"))
        self.launch = self.enterContext(patch("os.execve"))
        self.cwd = self.enterContext(patch("os.chdir"))
        self.confirm = self.enterContext(patch("builtins.input", return_value="SIM"))
        self.exe = self.home / "Meus Jogos" / "Jogo $(teste) 64.EXE"
        self.exe.parent.mkdir()
        self.exe.touch()
        self.wine = self.home / "wine"
        self.wine.touch(mode=0o700)
        self.enterContext(patch.object(wine, "WINE", self.wine))
        helper = Path(__file__).resolve().parents[1] / "image/robojon-wine"
        self.enterContext(patch.object(wine, "HELPER", str(helper)))
        self.library = self.home / "robojon/games.json"
        self.library.parent.mkdir()

    def test_check_and_root_never_install_or_launch(self):
        self.user.return_value = 0
        self.assertEqual(wine.main([]), 0)
        self.assertEqual(wine.main(["--check"]), 0)
        for args in (["--install"], ["--add", str(self.exe)], ["--run", str(self.exe)]):
            self.assertEqual(wine.main(args), 1)
        self.launch.assert_not_called()
        self.package.assert_not_called()
        self.assertFalse(self.library.exists())

    def install(self, *, cmdline="quiet", fs="ext4", foreign="i386", live=False):
        with patch.object(Path, "exists", return_value=live), \
             patch.object(Path, "read_text", side_effect=[cmdline, "13.3"]), \
             patch.object(wine, "_query", side_effect=[fs, "amd64", foreign]):
            return wine.main(["--install"])

    def test_live_or_missing_i386(self):
        self.assertEqual(self.install(live=True), 1)
        self.assertEqual(self.install(cmdline="quiet boot=live splash"), 1)
        self.assertEqual(self.install(fs="overlay"), 1)
        self.assertEqual(self.install(foreign=""), 1)
        self.confirm.assert_not_called()
        self.package.assert_not_called()

    def test_cancellation_and_simulation_failure(self):
        self.confirm.side_effect = ["NÃO", "SIM", "NÃO", "SIM"]
        self.assertEqual(self.install(), 1)
        self.package.assert_not_called()
        self.assertEqual(self.install(), 1)
        self.assertEqual(self.package.call_count, 2)
        self.package.reset_mock()
        self.package.side_effect = [None, subprocess.CalledProcessError(100, "apt-get")]
        self.assertEqual(self.install(), 1)
        self.assertEqual(self.package.call_count, 2)

    def test_install_simulates_same_packages_without_removals(self):
        self.assertEqual(self.install(), 0)
        self.assertEqual(self.confirm.call_count, 2)
        update, simulate, install = self.package.call_args_list
        self.assertIn("update", update.args[0])
        self.assertEqual(simulate.args[0][:2], ["/usr/bin/apt-get", "--simulate"])
        self.assertEqual(install.args[0][:2], ["/usr/bin/sudo", "/usr/bin/apt-get"])
        self.assertEqual(simulate.args[0][2:], install.args[0][2:])
        self.assertTrue({"wine64", "wine32:i386", "--no-remove"} <= set(install.args[0]))
        self.assertNotIn("-y", install.args[0])

    def test_add_preserves_existing_and_launches_without_shell(self):
        original = {"id": "other", "command": ["existing"], "other": {"a": 3}}
        self.library.write_text(json.dumps([original]))
        self.assertEqual(wine.main(["--add", str(self.exe), "--name", "Meu jogo"]), 0)
        self.launch.assert_not_called()
        contents = self.library.read_text()
        self.assertEqual(json.loads(contents)[0], original)
        self.assertEqual(wine.main(["--add", str(self.exe)]), 1)
        self.assertEqual(self.library.read_text(), contents)
        game, = runtime._custom_games()
        self.assertTrue(game.available)
        self.assertEqual(game.name, "Meu jogo")
        self.assertEqual(game.command, (wine.HELPER, "--run", str(self.exe)))
        self.assertEqual(game.cwd, str(self.exe.parent))
        self.assertEqual(wine.main(game.command[1:]), 0)
        self.cwd.assert_called_once_with(self.exe.parent)
        self.assertEqual(self.launch.call_args.args[1], [str(self.wine), str(self.exe)])
        prefix = Path(self.launch.call_args.args[2]["WINEPREFIX"])
        self.assertTrue(prefix.is_dir())
        second = self.home / self.exe.name
        second.touch()
        self.assertEqual(wine.main(["--run", str(second)]), 0)
        self.assertNotEqual(self.launch.call_args.args[2]["WINEPREFIX"], str(prefix))

    def test_refuses_unreadable_library_links_and_invalid_executable(self):
        for content in ("", "{", "{}", "[1]", " " * (wine.MAX_LIBRARY + 1)):
            self.library.write_text(content)
            self.assertEqual(wine.main(["--add", str(self.exe)]), 1)
            self.assertEqual(self.library.read_text(), content)
        self.library.unlink()
        other = self.home / "outro.json"
        other.write_text("[]")
        self.library.symlink_to(other)
        self.assertEqual(wine.main(["--add", str(self.exe)]), 1)
        self.assertEqual(other.read_text(), "[]")
        self.assertTrue(self.library.is_symlink())
        self.assertEqual(wine.main(["--run", str(other)]), 1)
        self.wine.unlink()
        self.assertEqual(wine.main(["--run", str(self.exe)]), 1)
        self.launch.assert_not_called()
