import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from xml.sax.saxutils import quoteattr

from robojon import documents


class DocumentTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, HOME=str(self.root),
                                     XDG_CONFIG_HOME=str(self.root / "config"),
                                     XDG_DATA_HOME=str(self.root / "data")))
        self.legacy = self.root / "data/recently-used.xbel"
        self.native = self.root / "config/libreoffice/4/user/registrymodifications.xcu"
        self.legacy.parent.mkdir()
        self.native.parent.mkdir(parents=True)
        self.files = [self.root / f"Planilha de férias {i}.ODS" for i in range(7)]
        for path in self.files:
            path.touch()

    def history(self, entries, options=""):
        rows = "".join(
            f'<node oor:name="{index}" oor:op="replace"><prop oor:name="HistoryItemRef">'
            f'<value>{uri}</value></prop></node>' for index, uri in entries
        )
        self.native.write_text(
            '<oor:items xmlns:oor="http://openoffice.org/2001/registry">'
            '<item oor:path="/org.openoffice.Office.Histories/Histories/'
            'org.openoffice.Office.Histories:HistoryInfo[\'PickList\']/OrderList">'
            f'{rows}</item>{options}</oor:items>'
        )

    def test_order_limit_and_duplicate(self):
        self.history([(i + 1, path.as_uri()) for i, path in reversed(list(enumerate(self.files)))]
                     + [(0, self.files[0].as_uri())])
        self.assertEqual(documents.recent(), self.files[:5])

    def test_xbel_private_entries_and_cleared_profile(self):
        self.assertEqual(documents.recent(), [])
        def bookmark(i, name="LibreOffice", extra=""):
            uri = quoteattr(self.files[i].as_uri())
            return (f'<bookmark href={uri} modified="2026-01-0{i}T12:00:00Z"><info><metadata>'
                    f'<b:application name="{name}"/>{extra}</metadata></info></bookmark>')
        self.legacy.write_text(
            '<xbel xmlns:b="http://www.freedesktop.org/standards/desktop-bookmarks">'
            + bookmark(1) + bookmark(2, "Outros") + bookmark(3, extra="<b:private/>")
            + bookmark(4) + '</xbel>'
        )
        self.assertEqual(documents.recent(), [self.files[4], self.files[1]])
        self.history([])
        self.assertEqual(documents.recent(), [])
        self.history([(0, self.files[4].as_uri())],
                     '<item oor:path="/org.openoffice.Office.Common/History">'
                     '<prop oor:name="PickListSize"><value>0</value></prop></item>')
        self.assertEqual(documents.recent(), [])

    def test_missing_private_remote_unreadable_and_malformed(self):
        symlink = self.root / "link.docx"
        symlink.symlink_to(self.files[1])
        pipe = self.root / "teste.odt"
        os.mkfifo(pipe)
        invalid = [self.root / "teste.desktop", self.root / "a\n.odt", self.root / "filme.avi"]
        for path in invalid:
            path.touch()
        real = self.files[0].as_uri()
        urls = [real.replace("file:", "https:"), real.replace("file://", "file://outro"),
                real + "?senha=aviso", "file:///tmp/%00.odt", "file://[quebrado/a.ods",
                "file:teste.docx", "file:///tmp/%FF.docx", symlink.as_uri(),
                pipe.as_uri(), (self.root / "inexistente.ods").as_uri(),
                *(path.as_uri() for path in invalid), real]
        self.history(enumerate(urls))
        with patch.object(documents.subprocess, "Popen") as popen:
            self.assertEqual(documents.recent(), [self.files[0]])
            with patch.object(os, "access", return_value=False):
                self.assertEqual(documents.recent(), [])
            popen.assert_not_called()

    def test_invalid_history(self):
        for text in ('<truncated', '<!DOCTYPE x []><x/>', '<x/>'):
            self.native.write_text(text)
            self.assertEqual(documents.recent(), [])
        self.history([(0, self.files[1].as_uri())])
        with patch.object(documents, "_MAX_XML", 10):
            self.assertEqual(documents.recent(), [])

    @patch.object(documents.subprocess, "Popen")
    def test_open_validates_again_and_does_not_interpret_arguments(self, popen):
        path = self.root / "Resumo ; $(férias) #2026.docx"
        path.touch()
        self.assertIs(documents.launch(path), popen.return_value)
        popen.assert_called_once_with(["libreoffice", str(path)])
        path.unlink()
        for invalid in [path, Path("relativo.docx"), self.root / "invalido.png"]:
            with self.assertRaises(ValueError):
                documents.launch(invalid)
        self.assertEqual(popen.call_count, 1)

    @patch.object(documents.subprocess, "Popen")
    def test_picker_uses_separate_process(self, popen):
        for isolated in (True, False):
            with patch.object(documents.sys, "flags", SimpleNamespace(isolated=isolated)):
                self.assertIs(documents.launch(None), popen.return_value)
            args = popen.call_args.args[0]
            self.assertEqual(args[-2:], ["-m", "robojon.documents"])
            self.assertEqual("-I" in args, isolated)
