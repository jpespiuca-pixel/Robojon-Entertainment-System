import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from robojon import apps


class OfficeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.user = root / "meus atalhos"
        self.system = root / "sistema"
        self.enterContext(patch.dict(os.environ, {
            "XDG_CURRENT_DESKTOP": "XFCE",
            "XDG_DATA_HOME": str(self.user),
            "XDG_DATA_DIRS": str(self.system),
        }))

    def desktop(self, name, *, root=None, extra=""):
        path = (root or self.system) / "applications" / f"{name}.desktop"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"[Desktop Entry]\nType=Application\nName={name}\n"
                        f"Exec=/bin/true %U\nIcon={name}\n{extra}\n")
        return str(path)

    def test_office_order_and_native_icon_names(self):
        for name in ("xfce-settings-manager", "thunar", "firefox-esr", "xfce4-terminal",
                     "libreoffice-startcenter", "libreoffice-math", "libreoffice-draw"):
            self.desktop(name)
        icons = self.system / "icons/hicolor/128x128/apps"
        icons.mkdir(parents=True)
        modules = ["libreoffice-writer", "libreoffice-calc", "libreoffice-impress"]
        for name in reversed(modules):
            self.desktop(name)
            (icons / f"{name}.png").touch()
        catalog = apps.list_apps()
        self.assertEqual([app.name for app in catalog[:7]],
                         ["Firefox ESR", "Arquivos", "Terminal", "LibreOffice Writer",
                          "LibreOffice Calc", "LibreOffice Impress", "Ajustes"])
        self.assertEqual([app.icon for app in catalog[3:6]],
                         [str(icons / f"{name}.png") for name in modules])
        self.assertEqual({app.id for app in catalog[7:]},
                         {f"libreoffice-{module}.desktop" for module in ("startcenter", "math", "draw")})

    def test_user_override_and_disabled_or_absent_modules(self):
        self.desktop("libreoffice-writer")
        self.desktop("libreoffice-calc")
        override = self.desktop("libreoffice-writer", root=self.user)
        self.desktop("libreoffice-calc", root=self.user, extra="Hidden=true")
        writer, = apps.list_apps()
        self.assertEqual(writer.filename, override)
        self.assertEqual(writer.name, "LibreOffice Writer")
