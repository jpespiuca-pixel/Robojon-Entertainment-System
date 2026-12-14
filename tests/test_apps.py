import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from robojon import apps


class AppsTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.system = Path(root.name) / "sistema"
        self.user = Path(root.name) / "meus aplicativos"
        env = patch.dict(os.environ, {
            "XDG_CURRENT_DESKTOP": "XFCE",
            "XDG_DATA_HOME": str(self.user),
            "XDG_DATA_DIRS": str(self.system),
        })
        env.start()
        self.addCleanup(env.stop)

    def desktop(self, name, *, root=None, extra="", command="/bin/true %U"):
        path = (root or self.system) / "applications" / (name + ".desktop")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"[Desktop Entry]\nName={name}\nType=Application\nExec={command}\n{extra}\n")
        return path

    def test_priority_visibility_and_xdg_overrides(self):
        for identifier in ("thunar", "xfce4-terminal", "firefox-esr", "zeta", "Alpha",
                           "luanti", "robojon", "trigger-rally", "neverball", "steam", "steam_app_123"):
            self.desktop(identifier)
        self.desktop("xfce-settings-manager", extra="OnlyShowIn=XFCE;\nCategories=DesktopSettings;")
        self.desktop("xfce-mouse-settings", extra="Categories=X-XFCE-SettingsDialog;")
        self.desktop("wrapper", extra="Categories=X-Xfce-Toplevel;")
        self.desktop("outro", extra="OnlyShowIn=KDE;")
        self.desktop("escondido", extra="NotShowIn=XFCE;")
        self.desktop("auxiliar", extra="NoDisplay=true")
        self.desktop("ausente", extra="TryExec=/bin/inexistente-robojon")
        self.desktop("oculto")
        self.desktop("oculto", root=self.user, extra="Hidden=true")
        self.desktop("malformado").write_text("???")
        override = self.desktop("Alpha", root=self.user)
        result = apps.list_apps()
        self.assertEqual([a.name for a in result], ["Firefox ESR", "Arquivos", "Terminal", "Ajustes",
                                                   "Alpha", "zeta"])
        self.assertEqual(result[4].filename, str(override))
        self.assertEqual(result[4].id, "Alpha.desktop")

    def test_icon_paths_and_missing_icons(self):
        png = self.system / "icons/hicolor/128x128/apps/org.example.test.png"
        png.parent.mkdir(parents=True)
        png.touch()
        svg = self.user / "local.svg"
        svg.parent.mkdir(parents=True)
        svg.touch()
        self.desktop("named", extra="Icon=org.example.test")
        self.desktop("absolute", extra=f"Icon={svg}")
        self.desktop("missing", extra="Icon=missing")
        self.desktop("relative", extra="Icon=../local.svg")
        icons = {app.name: app.icon for app in apps.list_apps()}
        self.assertEqual(icons, {"named": str(png), "absolute": str(svg), "missing": None, "relative": None})

    def test_launch_preserves_field_codes_and_argument_boundaries(self):
        if apps.Gio is None and not shutil.which("gio"):
            self.skipTest("Instale libglib2.0-bin ou python3-gi para executar o teste.")
        # GIO lança só um script de teste. Nenhuma janela ou rede é necessária.
        script = self.user / "conferir argumentos.py"
        self.user.mkdir()
        script.write_text("import json, sys, pathlib\n"
                          "pathlib.Path(sys.argv[1]).write_text(json.dumps(sys.argv[2:]))\n")
        output = self.user / "resultado.json"
        self.desktop("Teste local", root=self.user,
                     command=f'"{sys.executable}" "{script}" "{output}" %c %F "um argumento"')
        apps.launch(apps.list_apps()[0])
        limit = time.monotonic() + 5
        while not output.exists() and time.monotonic() < limit:
            time.sleep(.02)
        self.assertTrue(output.exists(), "GIO não iniciou o executável de teste")
        self.assertEqual(json.loads(output.read_text()), ["Teste local", "um argumento"])

    def test_missing_app_raises_oserror(self):
        path = self.desktop("excluido")
        app, = apps.list_apps()
        path.unlink()
        with self.assertRaises(OSError):
            apps.launch(app)

    def test_fallback_uses_gio_not_a_shell(self):
        path = self.desktop("Sem gi", command="/bin/true %u")
        with patch.object(apps, "Gio", None), patch.object(apps.subprocess, "run") as run:
            run.return_value.returncode = 1
            app, = apps.list_apps()
            with self.assertRaises(OSError):
                apps.launch(app)
            run.assert_called_once_with(["gio", "launch", str(path)])


if __name__ == "__main__":
    unittest.main()
