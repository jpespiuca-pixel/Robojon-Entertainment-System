import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame as pg

from robojon import artwork, runtime as rt


class ArtworkTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = patch.dict(os.environ, HOME=folder.name, XDG_CONFIG_HOME=folder.name)
        env.start()
        self.addCleanup(env.stop)
        self.game = rt.Game("steam-321", "Teste", ("steam",), "steam")
        self.header = self.root / ".local/share/Steam/appcache/librarycache/321/abc.png"
        self.header.parent.mkdir(parents=True)
        photo = pg.Surface((460, 215), depth=8)
        photo.set_palette_at(1, (255, 80, 123))
        photo.fill(1)
        pg.image.save(photo, self.header)

    def test_steam_indexed_png_in_tile_and_background(self):
        self.assertEqual(rt.steam_cover(self.game), self.header)
        self.assertEqual(pg.image.load(self.header).get_bitsize(), 8)
        for size in ((235, 141), (1440, 810)):
            panel = artwork.panel(self.game, size)
            self.assertEqual(panel.get_size(), size)
            # O filtro bilinear arredonda os canais de cor ao reduzir a imagem.
            for channel, expected in zip(panel.get_at((50, 50)), (255, 80, 123)):
                self.assertAlmostEqual(channel, expected, delta=5)

    def test_custom_art_overrides_and_falls_back_to_steam(self):
        covers = self.root / "robojon/covers"
        covers.mkdir(parents=True)
        custom = covers / "steam-321.png"
        art = pg.Surface((120, 90))
        art.fill((12, 220, 140))
        pg.image.save(art, custom)
        self.assertEqual(artwork.screenshot(self.game).get_size(), (120, 90))
        custom.write_bytes(b"incompleta")
        self.assertEqual(artwork.screenshot(self.game).get_size(), (460, 215))

    def test_local_game_with_custom_art(self):
        covers = self.root / "robojon/covers"
        covers.mkdir(parents=True)
        game = rt.Game("local-corrida", "Corrida", ("corrida",))
        self.assertIsNone(artwork.screenshot(game))
        pg.image.save(pg.Surface((300, 200)), covers / "local-corrida.jpg")
        self.assertEqual(artwork.screenshot(game).get_size(), (300, 200))
