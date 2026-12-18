"""Fluxo do assistente com executáveis e terminais simulados."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from robojon import flatpak as fp


class FlatpakTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, FLATPAK_USER_DIR=str(self.home / "account"),
                                      FLATPAK_SYSTEM_DIR=str(self.home / "system")))
        self.enterContext(patch.object(fp.runtime, "which_tool", side_effect={"lutris": "/usr/bin/lutris"}.get))
        self.enterContext(patch.object(fp.os, "access", return_value=True))
        self.uid = self.enterContext(patch.object(fp.os, "geteuid", return_value=1000))
        self.live = self.enterContext(patch.object(fp.system, "_live", return_value=False))
        self.run = self.enterContext(patch.object(fp.subprocess, "run"))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.errors = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.input = self.enterContext(patch("builtins.input", return_value="SIM"))
        self.existing = self.remote("https://dl.flathub.org/repo/")
        self.run.return_value = self.existing

    @staticmethod
    def remote(url, options="user"):
        return subprocess.CompletedProcess([], 0, f"flathub\t{url}\t{options}\n" if url else "")

    def commands(self):
        return [call.args[0] for call in self.run.call_args_list]

    def test_local_status_and_no_duplicate(self):
        for root, package in (("account", "com.heroicgameslauncher.hgl"), ("system", "com.usebottles.bottles")):
            active = self.home / root / "app" / package / "current/active"
            active.mkdir(parents=True)
            (active / "metadata").touch()
        self.assertEqual(fp.main(["--check"]), 0)
        output = self.output.getvalue()
        self.assertIn("Heroic Games Launcher — Flatpak pessoal", output)
        self.assertIn("Bottles — Flatpak do sistema", output)
        self.assertIn("Lutris — nativo", output)
        self.assertEqual(fp.main(["--install", "heroic"]), 0)
        self.input.assert_not_called()
        self.run.assert_not_called()

    def test_no_install_as_root_or_in_live(self):
        self.uid.return_value = 0
        self.assertEqual(fp.main(["--install", "bottles"]), 1)
        self.uid.return_value = 1000
        self.live.return_value = True
        self.assertEqual(fp.main(["--install", "bottles"]), 1)
        self.assertEqual(fp.main([]), 0)
        self.input.assert_not_called()
        self.run.assert_not_called()

    def test_numbered_selection_and_new_remote(self):
        self.input.side_effect = ["3", "SIM"]
        self.run.side_effect = [self.remote(""), None, self.existing, None]
        self.assertEqual(fp.main([]), 0)
        commands = self.commands()
        self.assertEqual(commands[1], [fp.FLATPAK, "remote-add", "--user", "--from", "flathub",
                                       "https://flathub.org/repo/flathub.flatpakrepo"])
        self.assertEqual(commands[3], [fp.FLATPAK, "install", "--user", "flathub", "com.usebottles.bottles"])
        for call in self.run.call_args_list:
            self.assertIn("--user", call.args[0])
            self.assertTrue(call.kwargs["check"])
            self.assertFalse(call.kwargs.get("shell"))

    def test_existing_remote_uses_individual_package(self):
        for key, package in (("heroic", "com.heroicgameslauncher.hgl"), ("lutris", "net.lutris.Lutris")):
            self.run.reset_mock()
            self.assertEqual(fp.main(["--install", key]), 0)
            self.assertEqual(self.commands()[-1], [fp.FLATPAK, "install", "--user", "flathub", package])
            self.assertFalse(any("remote-add" in cmd for cmd in self.commands()))

    def test_confirmation_is_required_before_writes(self):
        self.run.return_value = self.remote("")
        self.input.side_effect = ["", "1", "sim", "--install"]
        self.assertEqual(fp.main([]), 0)
        self.assertEqual(fp.main([]), 0)
        self.assertEqual(fp.main([]), 1)
        self.assertEqual([cmd[1] for cmd in self.commands()], ["remotes"])

    def test_unknown_disabled_or_unverified_remote_is_rejected(self):
        for url, options in (("https://example.com/repo", "user"),
                             ("https://dl.flathub.org/repo", "user,no-gpg-verify"),
                             ("https://flathub.org/repo/", "user,disabled")):
            self.run.return_value = self.remote(url, options)
            self.assertEqual(fp.main(["--install", "lutris"]), 1)
        self.input.assert_not_called()
        self.assertTrue(all(cmd[1] == "remotes" for cmd in self.commands()))

    def test_remote_changed_or_failed(self):
        self.run.side_effect = [self.existing, self.remote("https://example.com/repo"),
                                subprocess.CalledProcessError(1, "flatpak")]
        self.assertEqual(fp.main(["--install", "heroic"]), 1)
        self.assertEqual(fp.main(["--install", "heroic"]), 1)
        self.assertTrue(all(cmd[1] == "remotes" for cmd in self.commands()))
