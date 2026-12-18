import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame as pg

from robojon import artwork, runtime as rt, stores


class StoreArtTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.config = self.home / "config"
        self.data = self.home / "dados"
        self.enterContext(patch.dict(os.environ, HOME=str(self.home),
                                     XDG_CONFIG_HOME=str(self.config), XDG_DATA_HOME=str(self.data),
                                     XDG_DATA_DIRS=str(self.home / "system"),
                                     FLATPAK_USER_DIR=str(self.home / "user-flatpak"),
                                     FLATPAK_SYSTEM_DIR=str(self.home / "system-flatpak")))
        artwork.icon.cache_clear()
        self.addCleanup(artwork.icon.cache_clear)

    def image(self, path, size=(96, 96)):
        path.parent.mkdir(parents=True, exist_ok=True)
        surface = pg.Surface(size)
        surface.fill((252, 24, 64))
        pg.image.save(surface, path)
        return path

    def test_native_and_flatpak_icons(self):
        self.image(self.data / "icons/hicolor/96x96/apps/lutris.png")
        for key, root in (("bottles", "system-flatpak"), ("heroic", "user-flatpak")):
            name = stores.CLIENTS[key][1] + ".png"
            self.image(self.home / root / "exports/share/icons/hicolor/128x128/apps" / name)
        for key in ("bottles", "heroic", "lutris"):
            self.assertEqual(artwork.icon(key, 83).get_size(), (83, 83))
            self.assertEqual(artwork.icon(key, 220).get_size(), (220, 220))

    def test_broken_icon_uses_scalable_alternative(self):
        self.image(self.data / "icons/hicolor/128x128/apps/heroic.png").write_bytes(b"")
        path = self.home / "system/icons/hicolor/scalable/apps/com.heroicgameslauncher.hgl.svg"
        path.parent.mkdir(parents=True)
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24">'
                        '<rect width="24" height="24" fill="red"/></svg>')
        self.assertEqual(artwork.icon("heroic", 83).get_at((40, 40)).r, 255)
        self.assertIsNone(artwork.icon("lutris", 83))

    def test_manual_cover_then_correct_lutris_cache(self):
        for game_id, root, width in (("lutris-9", self.data, 390),
                                     ("lutris-flatpak-9", self.home / ".var/app/net.lutris.Lutris/data", 420)):
            self.image(root / "lutris/banners/demo.jpg", (width, 200))
            game = rt.Game(game_id, "Jogo", ("lutris",), "store", art_slug="demo")
            manual = self.image(self.config / "robojon/covers" / (game_id + ".png"), (49, 25))
            self.assertEqual(artwork.screenshot(game).get_size(), (49, 25))
            manual.write_bytes(b"quebrada")
            self.assertEqual(artwork.screenshot(game).get_size(), (width, 200))

    def test_heroic_uses_game_icon_only_without_manual_cover(self):
        package = stores.CLIENTS["heroic"][1]
        game = rt.Game("heroic-legendary-Game.1", "Jogo", ("flatpak", "run", package), "store")
        self.image(self.home / ".var/app" / package / "config/heroic/icons/Game.1.png")
        self.assertGreater(artwork.panel(game, (235, 141)).get_at((117, 52)).r, 230)
        self.image(self.config / "robojon/covers/heroic-legendary-Game.1.png", (311, 204))
        self.assertEqual(artwork.screenshot(game).get_size(), (311, 204))

    def test_title_can_fall_back_to_store_badge(self):
        self.image(self.data / "pixmaps/lutris.png")
        game = rt.Game("lutris-9", "Demo", ("lutris",), "store")
        self.assertGreater(artwork.panel(game, (235, 141)).get_at((117, 52)).r, 230)

    def test_cache_ignores_path_traversal_and_symlinks_outside_store(self):
        outside = self.image(self.data / "outside.jpg")
        folder = self.data / "lutris/banners"
        folder.mkdir(parents=True)
        (folder / "link.jpg").symlink_to(outside)
        for slug in ("../../outside", "link", "bad\x00slug", ""):
            game = rt.Game("lutris-12", "Demo", ("lutris",), "store", art_slug=slug)
            self.assertIsNone(artwork.screenshot(game))
