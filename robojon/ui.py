"""Interface de sofá. Renderiza novamente só ao navegar ou mudar o relógio."""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
import platform
import time
from zipfile import BadZipFile, ZipFile
from io import BytesIO

import pygame as pg

from . import runtime as rt
from . import __version__, artwork, graphics, stores

SIZE = (1440, 810)
WHITE = (250, 252, 255)
DIM = (190, 200, 226)
PALETTES = {
    "aurora": ("Aurora", (126, 245, 255)),
    "coral": ("Coral", (255, 154, 126)),
    "lunar": ("Lunar", (203, 172, 255)),
    "solar": ("Solar", (255, 220, 95)),
}
DARK = (8, 14, 35)
ASSETS = Path(__file__).with_name("assets")
PROFILES = {"auto": "Automático", "low": "Leve", "balanced": "Equilibrado",
            "performance": "Desempenho"}
TABS = ("Jogos", "Desempenho", "Dispositivos", "Energia e manutenção", "Sistema", "Personalizar", "Aplicativos", "Compatibilidade")


COLUMNS = 5
PAGE_SIZE = 3 * COLUMNS

# Ícones do painel desenhados em uma mesma grade de 24 pontos.
SYMBOLS = {
    "performance": "M3 18a10 10 0 1 1 18 0H3M12 14l5-6M6 10l1 1M12 5v2",
    "devices": "M7 6h10q3 0 4 6l1 5q0 4-4 1l-3-3H9l-3 3q-4 3-4-1l1-5q1-6 4-6ZM6 11h4M8 9v4M15 12h.2M18 10h.2",
    "look": "M4 7h4m5 0h7M4 17h8m5 0h3M13 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
    "refresh": "M20 9a8 8 0 0 0-14-3L3 9m0-5v5h5m-4 6a8 8 0 0 0 14 3l3-3m0 5v-5h-5",
    "terminal": "M3 4h18v16H3ZM7 9l3 3-3 3m6 0h4",
    "compat": "M7 5h10q2 0 2 2v10q0 2-2 2H7q-2 0-2-2V7q0-2 2-2M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3M8 12l3 3 5-6",
    "documents": "M6 2h8l5 5v15H5V2h1M14 2v6h5M9 12h6m-6 5h6",
    "folder": "M2 7V5q0-1 2-1h6l3 3h7q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Z",
    "desktop": "M3 4h18v13H3ZM12 17v3M8 21h8",
    "power": "M12 2v10M6 5a9 9 0 1 0 12 0",
    "network": "M2 8q10-9 20 0M5 12q7-6 14 0M9 16q3-3 6 0M12 19v1",
    "volume": "M3 9h4l5-5v16l-5-5H3ZM16 8q4 4 0 8M19 5q6 7 0 14",
    "storage": "M3 15l3-11h12l3 11v5H3ZM3 14h18M6 17h1m3 0h1",
}


@lru_cache(maxsize=64)
def symbol(key, color):
    stroke = "#%02x%02x%02x" % color
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="56" height="56" viewBox="0 0 24 24">'
           f'<path fill="none" stroke="{stroke}" stroke-width="1.9" stroke-linecap="round" '
           f'stroke-linejoin="round" d="{SYMBOLS[key]}"/></svg>')
    return pg.transform.smoothscale(pg.image.load(BytesIO(svg.encode()), "symbol.svg"), (28, 28))


@lru_cache(maxsize=32)
def font(size, bold):
    path = Path("/usr/share/fonts/truetype/dejavu") / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")
    return pg.font.Font(str(path), size) if path.exists() else pg.font.SysFont("dejavusans", size, bold)


def details(game):
    if game.id == "orbita":
        return "Troque de órbita, desvie dos satélites e colete cristais.", "Jogar"
    if game.id == "neverball":
        return "Incline o cenário, junte moedas e alcance o portal.", "Jogar"
    if game.id == "luanti":
        return "Crie um mundo de blocos e explore no seu ritmo.", "Jogar"
    if game.id == "trigger-rally":
        return "Enfrente curvas de terra numa corrida contra o relógio.", "Jogar"
    if game.id == "steam":
        return "Use o controle para explorar a Steam em tela cheia.", "Big Picture"
    if game.kind == "store":
        if game.id in stores.CLIENTS:
            return "Abra o aplicativo para gerenciar seus jogos.", "Abrir"
        return "Instalado pela loja neste computador.", "Jogar"
    if game.kind == "desktop":
        return "Instalado na área de trabalho do Linux.", "Jogar"
    if game.kind == "steam":
        return "Instalado pela Steam neste computador.", "Jogar"
    return game.hint or "Adicionado a partir deste computador.", "Jogar"


class View:
    def __init__(self):
        self.canvas = pg.Surface(SIZE)
        self.accent = PALETTES["aurora"][1]
        self.hits = []
        self.mascot = pg.image.load(ASSETS / "robojon.svg").convert_alpha()
        self.mark = pg.transform.smoothscale(self.mascot, (74, 74))
        self.space = pg.image.load(ASSETS / "orbita.png").convert()
        self.orbit = pg.transform.smoothscale(self.mascot, (198, 198))
        self.banner = pg.transform.smoothscale(self.space, (705, 397)).subsurface((0, 26, 705, 246)).copy().convert_alpha()
        gradient = pg.Surface(self.banner.get_size(), pg.SRCALPHA)
        for x in range(705):
            pg.draw.line(gradient, (20, 38, 83, max(55, 254-int(x*.31))), (x, 0), (x, 245))
        self.banner.blit(gradient, (0, 0))
        gradient.fill((0, 0, 0, 0))
        pg.draw.rect(gradient, WHITE, gradient.get_rect(), border_radius=24)
        self.banner.blit(gradient, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        self.shade = pg.Surface(SIZE, pg.SRCALPHA)
        for x in range(SIZE[0]):
            pg.draw.line(self.shade, (*DARK, int(230 * max(0, 1 - x / 1020))), (x, 0), (x, 809))
        self.fade = pg.Surface(SIZE, pg.SRCALPHA)
        for y in range(SIZE[1]):
            alpha = max(0, 172 - y * 1.2, min(252, (y - 414) * .79))
            pg.draw.line(self.fade, (5, 9, 27, int(alpha)), (0, y), (1439, y))

    @lru_cache(maxsize=2)
    def backdrop(self, game):
        if not game or game.id == "orbita":
            bg = pg.transform.smoothscale(self.space, SIZE)
        else:
            bg = artwork.panel(game, SIZE, hero=True)
        bg.blit(self.shade, (0, 0))
        bg.blit(self.fade, (0, 0))
        return bg

    @lru_cache(maxsize=8)
    def cover(self, game):
        tile = pg.Surface((235, 141), pg.SRCALPHA)
        tile.blit(artwork.panel(game, tile.get_size()), (0, 0))
        gradient = pg.Surface(tile.get_size(), pg.SRCALPHA)
        for y in range(60, 141):
            pg.draw.line(gradient, (3, 6, 22, int(238 * (y-60) / 80)), (0, y), (234, y))
        tile.blit(gradient, (0, 0))
        mask = pg.Surface(tile.get_size(), pg.SRCALPHA)
        pg.draw.rect(mask, WHITE, mask.get_rect(), border_radius=15)
        tile.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        return tile

    def text(self, text, x, y, size=21, color=WHITE, bold=False, limit=1300, right=False, centered=False):
        face = font(size, bold)
        text = text.replace("\0", "").replace("\n", " ")[:150]
        while len(text) > 1 and face.size(text)[0] > limit:
            text = text[:-2] + "…"
        glyphs = face.render(text, True, color)
        offset = glyphs.get_width() if right else glyphs.get_width()//2 if centered else 0
        return self.canvas.blit(glyphs, (x - offset, y))

    def header(self, app):
        c = self.canvas
        # Símbolo compartilhado entre sessão, painel e área de trabalho.
        c.blit(self.mark, (69, 24))
        self.text("ROBOJON", 150, 45, 27, WHITE, True)
        active = 6 if app.tab == 8 else app.tab if app.tab in (0, 6) else 4
        for name, x, tab in (("Jogos", 356, 0), ("Sistema", 484, 4), ("Apps", 658, 6)):
            rect = self.text(name, x, 48, 22, WHITE if active == tab else DIM, True)
            if active == tab:
                pg.draw.rect(c, self.accent, (rect.x, 86, rect.w, 4), border_radius=2)
            self.hits.append((rect.inflate(44, 38), ("tab", tab)))
        if app.battery is not None:
            self.text(f"{app.battery}%", 832, 51, 18, self.accent, right=True)
        terminal = pg.Rect(861, 37, 159, 50)
        pg.draw.rect(c, (15, 27, 58), terminal, border_radius=25)
        terminal_icon = artwork.icon("terminal", 33)
        if terminal_icon:
            c.blit(terminal_icon, (875, 45))
        else:
            self.text(">_", 878, 49, 18, self.accent, True)
        self.text("Terminal", 916, 49, 19, WHITE, True)
        self.hits.append((terminal, ("terminal", None)))
        steam = pg.Rect(1035, 37, 190, 50)
        pg.draw.rect(c, (15, 27, 58), steam, border_radius=25)
        pg.draw.rect(c, (122, 153, 205), steam, width=1, border_radius=25)
        shortcut = ("△" if app.playstation else "Y") if app.pads else "S"
        pg.draw.circle(c, self.accent if not app.pads or app.playstation else (255, 212, 91), (1063, 62), 15)
        self.text(shortcut, 1056, 51, 17, DARK, True)
        logo = artwork.icon("steam", 30)
        if logo:
            c.blit(logo, (1096, 47))
        self.text("Steam", 1134, 49, 20, WHITE, True)
        self.hits.append((steam, ("steam", None)))
        self.text(datetime.now().strftime("%H:%M"), 1360, 44, 28, bold=True, right=True)

    def library(self, app):
        current = app.games[app.index]
        info, button = details(current)
        size = 90 if len(current.name) < 12 else 50
        if current.kind == "steam":
            source = "BIG PICTURE" if current.id == "steam" else "STEAM"
        elif current.kind == "store":
            source = current.id.split("-")[0].upper()
        elif current.id.startswith("local-wine-"):
            source = "WINDOWS   /   WINE"
        elif current.id == "orbita":
            source = "ROBOJON   /   ARCADE"
        else:
            source = "JOGO LOCAL"
        pg.draw.line(self.canvas, self.accent, (81, 193), (108, 193), 3)
        pg.draw.circle(self.canvas, self.accent, (111, 193), 5)
        self.text(source, 129, 182, 17, self.accent, True)
        self.text(current.name, 74, 213 if size == 90 else 247, size, bold=True, limit=730)
        self.text(info, 81, 334, 22, limit=720)
        rect = pg.Rect(80, 403, font(22, True).size(button)[0] + 109, 63)
        pg.draw.rect(self.canvas, WHITE, rect, border_radius=32)
        pg.draw.polygon(self.canvas, DARK, [(117, 423), (117, 446), (136, 434)])
        self.text(button, 155, 420, 22, DARK, True)
        self.hits.append((rect, ("go", None)))
        fav = current.id in app.settings.favorites
        star = self.text("★" if fav else "☆", rect.right + 28, 409, 38, self.accent if fav else WHITE)
        self.hits.append((star.inflate(20, 12), ("favorite", None)))
        self.text("Biblioteca", 80, 522, 24, bold=True)
        if len(app.games) > 8:
            self.text(f"{app.index+1:02}   /   {len(app.games):02}", 1359, 526, 19, right=True)
        else:
            for i in range(len(app.games)):
                x = 1349 - (len(app.games)-1-i) * 25
                if i == app.index:
                    pg.draw.rect(self.canvas, self.accent, (x-10, 532, 20, 7), border_radius=4)
                else:
                    pg.draw.circle(self.canvas, DIM, (x, 535), 3)
        start = max(0, min(app.index-2, len(app.games)-5))
        for slot, game in enumerate(app.games[start:start+5]):
            i = slot + start
            selected = i == app.index
            box = pg.Rect(80 + slot * 261, 579 if selected else 585, 235, 141)
            if selected:
                pg.draw.rect(self.canvas, self.accent, box.inflate(14, 14), 3, border_radius=21)
            self.canvas.blit(self.cover(game), box)
            if game.id in app.settings.favorites:
                pg.draw.circle(self.canvas, DARK, (box.right-24, box.top+23), 16)
                self.text("★", box.right-33, box.top+10, 21, self.accent)
            self.text(game.name, box.x + 14, box.y + 102, 15 if len(game.name) > 18 else 19,
                      bold=True, limit=211)
            self.hits.append((box, ("game", i)))

    @staticmethod
    @lru_cache(maxsize=40)
    def app_icon(path):
        if not path:
            return None
        try:
            image = pg.image.load(path).convert_alpha()
            size = image.get_rect().fit(pg.Rect(0, 0, 74, 74)).size
            return pg.transform.smoothscale(image, size)
        except (OSError, ValueError, pg.error):
            return None

    def desktop(self, app):
        self.text("Aplicativos", 80, 142, 46, bold=True)
        docs = pg.Rect(821, 139, 265, 55)
        pg.draw.rect(self.canvas, (30, 44, 79), docs, border_radius=28)
        self.symbol("documents", 845, 153, self.accent)
        self.text("Documentos", 889, 154, 20, WHITE, True)
        self.hits.append((docs, ("documents", None)))
        windows = pg.Rect(1106, 139, 253, 55)
        pg.draw.rect(self.canvas, (30, 44, 79), windows, border_radius=28)
        self.symbol("desktop", 1130, 153, self.accent)
        self.text("Ver janelas", 1174, 154, 20, WHITE, True)
        self.hits.append((windows, ("windows", None)))
        count = len(app.applications)
        if not count:
            self.text("Nenhum aplicativo encontrado nesta sessão.", 80, 264, 24, DIM)
            return

        page = app.cursor // PAGE_SIZE
        start = page * PAGE_SIZE
        for i, item in enumerate(app.applications[start:start + PAGE_SIZE]):
            active = start + i == app.cursor
            box = pg.Rect(80 + (i % COLUMNS)*260, 225 + (i // COLUMNS)*152, 240, 135)
            pg.draw.rect(self.canvas, (32, 51, 87) if active else (16, 28, 57), box, border_radius=21)
            pg.draw.rect(self.canvas, self.accent if active else (48, 63, 99),
                         box, width=4 if active else 1, border_radius=21)
            icon = self.app_icon(item.icon)
            center = (box.centerx, box.y+52)
            if icon:
                self.canvas.blit(icon, icon.get_rect(center=center))
            elif item.id == "nm-connection-editor.desktop":
                wifi = pg.transform.smoothscale(symbol("network", self.accent), (57, 57))
                self.canvas.blit(wifi, wifi.get_rect(center=center))
            else:
                pg.draw.circle(self.canvas, (47, 66, 107), center, 31)
                letter = item.name[0].upper()
                self.text(letter, center[0]-font(30, True).size(letter)[0]//2,
                          center[1]-18, 30, self.accent, True)
            self.text(item.name, box.centerx, box.y+96, 18, WHITE if active else DIM,
                      True, limit=211, centered=True)
            self.hits.append((box, ("app", i+start)))

        pages = (count + PAGE_SIZE - 1) // PAGE_SIZE
        self.text(app.applications[app.cursor].name, 80, 698, 20, self.accent, True, limit=885)
        if pages > 1:
            self.text(f"{page+1} / {pages}", 1261, 696, 19, WHITE, True, centered=True)
            for x, delta, name in ((1169, -1, "‹"), (1350, 1, "›")):
                if 0 <= page + delta < pages:
                    arrow = self.text(name, x, 680, 42, self.accent, centered=True)
                    self.hits.append((arrow.inflate(32, 8), ("page", delta)))

    def symbol(self, key, x, y, color):
        self.canvas.blit(symbol(key, color), (x, y))

    def documents(self, app):
        back = self.text("‹", 80, 132, 56, self.accent)
        self.hits.append((back.inflate(42, 22), ("back", None)))
        self.text("Documentos", 125, 142, 46, bold=True)
        if app.live:
            self.text("Sessão live   /   Salve em outra unidade antes de desligar.",
                      1359, 163, 18, self.accent, True, right=True)
        self.text("LIBREOFFICE", 80, 225, 17, self.accent, True)
        self.text("RECENTES", 692, 225, 17, self.accent, True)
        labels = {"writer": "Texto", "calc": "Planilha", "impress": "Apresentação",
                  "draw": "Desenho", "math": "Fórmula"}
        for i in range(1 + len(app.office)):
            r = pg.Rect(80, 267 + 75*i, 565, 63)
            selected = app.row == i
            color = DARK if selected else WHITE
            pg.draw.rect(self.canvas, self.accent if selected else (24, 37, 68), r, border_radius=18)
            self.hits.append((r, ("document", i)))
            if i == 0:
                self.symbol("folder", r.x+23, r.y+17, color)
                self.text("Abrir arquivo…", r.x+76, r.y+18, 22, color, True)
                continue
            name, entry = app.office[i-1]
            picture = self.app_icon(entry.icon)
            if picture:
                self.canvas.blit(pg.transform.smoothscale(picture, (40, 40)), (r.x+17, r.y+11))
            else:
                self.symbol("documents", r.x+23, r.y+17, color)
            self.text(labels[name], r.x+76, r.y+18, 22, color, True)
            self.text(name.title(), r.right-24, r.y+20, 19, DARK if selected else DIM, right=True)
        for i, path in enumerate(app.recent):
            index = i+1+len(app.office)
            r = pg.Rect(692, 267 + 90*i, 668, 78)
            selected = app.row == index
            color = DARK if selected else WHITE
            pg.draw.rect(self.canvas, self.accent if selected else (16, 28, 57), r, border_radius=18)
            self.hits.append((r, ("document", index)))
            self.symbol("documents", r.x+22, r.y+24, color)
            self.text(path.name, r.x+70, r.y+12, 21, color, True, limit=570)
            self.text(path.parent.name or "/", r.x+70, r.y+44, 17, DARK if selected else DIM, limit=570)
        if not app.recent:
            panel = pg.Rect(692, 267, 668, 438)
            pg.draw.rect(self.canvas, (16, 28, 57), panel, border_radius=22)
            self.canvas.blit(self.orbit, (927, 315))
            self.text("Nenhum documento recente", panel.centerx, 525, 26, WHITE, True, centered=True)
            self.text("Abra um arquivo ou crie um documento.", panel.centerx, 578, 20, DIM, centered=True)

    def dashboard(self, app):
        selected = app.options[app.row]
        effective = rt.effective_profile(app.settings, app.hw)
        fps = rt.FPS[effective]
        limit = f"Até {fps} FPS" if fps else "FPS sem limite"
        if app.settings.clean:
            limit = "Sem ferramentas extras"
        details = {
            "performance": (PROFILES[effective], limit, "Perfil de jogo"),
            "look": (PALETTES[app.settings.theme][0], "Sons ligados" if app.settings.sounds else "Sons desligados", "Personalização"),
            "devices": ("Dispositivos", "Áudio, tela e conexões", "Preferências"),
            "refresh": ("Biblioteca", "Buscar jogos instalados", "Atualização"),
            "terminal": ("Terminal", "Ctrl + Alt + T", "Atalho"),
            "compat": ("Compatibilidade", "Placa de vídeo, lojas e Wine", "Jogos"),
            "power": ("Energia", "Instalação e sessão" if app.live else "Atualizações e sessão", "Manutenção"),
        }
        title, detail, caption = details[selected]
        # O céu é o próprio fundo do jogo, visível através do cartão.
        rect = pg.Rect(655, 225, 705, 246)
        self.canvas.blit(self.banner, rect)
        self.canvas.blit(self.orbit, (1114, 247))
        self.text(caption.upper(), 693, 266, 17, self.accent, True)
        self.text(title, 689, 306, 44, WHITE, True, limit=413)
        self.text(detail, 693, 386, 21, WHITE, limit=400)
        self.hits.append((rect, ("go", None)))
        cards = [
            ("network", "Rede", app.network, "wifi"),
            ("volume", "Volume", f"{app.volume}%" if app.volume is not None else "Sem saída", "volume"),
            ("devices", "Controles", (f"{len(app.pads)} conectado" + ("s" if len(app.pads) > 1 else ""))
             if app.pads else "Nenhum conectado", "bluetooth"),
            ("storage", "Armazenamento", app.storage, "power"),
        ]
        for i, (key, label, value, target) in enumerate(cards):
            box = pg.Rect(655+361*(i%2), 490+123*(i//2), 344, 105)
            pg.draw.rect(self.canvas, (17, 29, 58), box, border_radius=20)
            pg.draw.rect(self.canvas, (45, 60, 95), box, 1, border_radius=20)
            self.symbol(key, box.x+21, box.y+20, self.accent)
            self.text(label, box.x+63, box.y+23, 18, DIM, True)
            self.text(value, box.x+23, box.y+56, 22, WHITE, True, limit=300)
            self.hits.append((box, ("quick", target)))

    def wallpaper_preview(self, mode):
        size = (576, 324)
        image = self.space
        if mode != "orbita":
            index = int(time.monotonic() * 12) % 120 if mode == "blackhole" else 0
            try:
                with ZipFile(ASSETS / "horizonte.zip") as archive:
                    data = archive.read(f"{index:03}.jpg")
                image = pg.image.load(BytesIO(data), "frame.jpg")
            except (KeyError, BadZipFile, OSError, pg.error):
                pass
        card = pg.transform.smoothscale(image, size).convert_alpha()
        mask = pg.Surface(size, pg.SRCALPHA)
        pg.draw.rect(mask, WHITE, mask.get_rect(), border_radius=20)
        card.blit(mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        self.canvas.blit(card, (780, 225))
        self.text("ÁREA DE TRABALHO", 780, 582, 17, self.accent, True)
        self.text("Use ← e → para trocar o fundo.", 780, 620, 21, bold=True)
        self.text("Veja em Apps → Ver janelas.", 780, 664, 20, DIM)

    def compatibility(self, app):
        help_text = {
            "diagnostics": ("Diagnóstico local", "Confira Vulkan, OpenGL, áudio e controles.",
                            "O relatório abre no terminal."),
            "gpu": ("Computadores híbridos", "Escolha a GPU para iniciar jogos nativos.",
                    "O padrão respeita a seleção do sistema."),
            "clean": ("Inicialização simples", "Desativa GameMode, MangoHud e Gamescope.",
                      "Experimente se um jogo fechar ao abrir."),
            "wined3d": ("Proton com OpenGL", "Alternativa para jogos Direct3D 9 a 11",
                        "em placas com suporte limitado ao Vulkan."),
            "stores": ("Clientes de jogos", "O Lutris já vem na imagem.",
                       "Instale Heroic e Bottles no sistema em disco."),
            "wine": ("Jogos de Windows", "O Wine é opcional no sistema em disco.",
                     "Após instalar, volte aqui e escolha um .exe."),
            "joystick": ("Controles USB e Bluetooth", "Teste os botões e eixos no jstest-gtk.",
                         "Emparelhe o Bluetooth em Dispositivos."),
        }
        key = app.options[app.row]
        title, line1, line2 = help_text[key]
        self.text("COMPATIBILIDADE", 770, 243, 17, self.accent, True)
        self.text(title, 770, 287, 32, bold=True, limit=590)
        self.text(line1, 770, 357, 21, DIM, limit=590)
        self.text(line2, 770, 398, 21, DIM, limit=590)
        if key in ("gpu", "clean", "wined3d"):
            self.text("STEAM NATIVA", 770, 508, 17, self.accent, True)
            self.text("Nas opções de inicialização do jogo, use", 770, 550, 21, DIM)
            self.text("robojon-run %command%", 770, 602, 24, self.accent, True)
        else:
            self.text("Super + Espaço reabre o menu.", 770, 572, 20, self.accent, True)

    def system(self, app):
        if app.tab != 4:
            back = self.text("‹", 80, 132, 56, self.accent)
            self.hits.append((back.inflate(42, 22), ("back", None)))
        self.text(TABS[app.tab], 79 if app.tab == 4 else 125, 142, 46, bold=True)
        if app.tab == 4:
            mode = "Sessão live" if app.live else "Robojon"
            self.text(f"{mode}   /   {__version__}", 1359, 164, 19, DIM, True, right=True)
        labels = {"look": "Personalizar", "theme": "Cor de destaque", "wallpaper": "Papel de parede",
                  "sounds": "Sons do menu", "terminal": "Terminal", "performance": "Desempenho", "devices": "Dispositivos",
                  "power": "Energia e manutenção", "profile": "Perfil de desempenho", "hud": "Métricas do MangoHud",
                  "scaling": "Ampliação FSR", "refresh": "Atualizar biblioteca",
                  "install": "Instalar no disco…", "compat": "Compatibilidade",
                  "gpu": "Placa de vídeo", "clean": "Iniciar sem extras", "wined3d": "Proton com OpenGL",
                  "stores": "Lojas de jogos", "joystick": "Testar controle", "diagnostics": "Diagnóstico",
                  "wine": "Adicionar jogo do Wine" if rt.which_tool("wine") else "Instalar Wine…",
                  "volume": "Volume", "wifi": "Conectar ao Wi-Fi", "network": "Conexões de rede", "bluetooth": "Bluetooth",
                  "display": "Tela e resolução", "audio": "Dispositivos de áudio",
                  "update": "Atualizar pacotes…", "shutdown": "Desligar", "reboot": "Reiniciar",
                  "suspend": "Suspender"}
        toggle = {False: "Desligado", True: "Ligado"}
        wallpapers = {"blackhole": "Buraco negro animado", "still": "Buraco negro fixo", "orbita": "Órbita"}
        gpu_names = {"auto": "Padrão do sistema", "nvidia": "NVIDIA PRIME", "mesa": "Outra GPU Mesa"}
        mode = app.settings.gpu if app.settings.gpu in graphics.modes(app.hw) else "auto"
        values = {"gpu": gpu_names[mode], "clean": toggle[app.settings.clean], "wined3d": toggle[app.settings.wined3d],
                  "wallpaper": wallpapers[app.settings.wallpaper],
                  "theme": PALETTES[app.settings.theme][0], "sounds": toggle[app.settings.sounds],
                  "profile": PROFILES[app.settings.profile], "hud": toggle[app.settings.hud],
                  "scaling": toggle[app.settings.scaling]}
        values["volume"] = f"−    {app.volume}%    +" if app.volume is not None else "Indisponível"
        for i, key in enumerate(app.options):
            row = pg.Rect(80, 225 + i*73, 535 if app.tab == 4 else 621, 61)
            active = i == app.row
            focus = self.accent if app.tab == 4 else WHITE
            pg.draw.rect(self.canvas, focus if active else (25, 37, 68), row, border_radius=16)
            if app.tab == 4:
                self.symbol(key, row.x+22, row.y+16, DARK if active else self.accent)
            self.text(labels[key], row.x + (68 if app.tab == 4 else 19), row.y + 18, 21, DARK if active else WHITE, True)
            self.text(values.get(key, "→"), row.right-19, row.y+18, 20, DARK if active else self.accent, right=True)
            self.hits.append((row, ("setting", i)))

        if app.confirm:
            self.text("CONFIRMAR AÇÃO", 770, 243, 17, self.accent, True)
            self.text(labels[app.confirm].rstrip("…") + "?", 770, 286, 32, bold=True)
            self.text("Salve seu progresso antes de continuar.", 770, 356, 21, DIM)
            for i, name in enumerate(("Confirmar", "Cancelar")):
                button = pg.Rect(770 + i*248, 421, 227, 62)
                pg.draw.rect(self.canvas, WHITE if not i else DIM, button, border_radius=31)
                self.text(name, button.x+51, 438, 21, DARK, True)
                self.hits.append((button, ("back" if i else "confirm", None)))
            return
        if app.tab == 5:
            if app.options[app.row] == "wallpaper":
                self.wallpaper_preview(app.settings.wallpaper)
                return
            self.canvas.blit(self.mascot, (909, 205))
            self.text("ROBOJON", 946, 460, 32, self.accent, True)
            for i, (_, color) in enumerate(PALETTES.values()):
                point = (931 + 71*i, 561)
                pg.draw.circle(self.canvas, color, point, 20)
                if self.accent == color:
                    pg.draw.circle(self.canvas, WHITE, point, 27, 2)
                self.hits.append((pg.Rect(point[0]-28, point[1]-28, 56, 56), ("palette", i)))
            hint = "mudar a cor" if app.row == 0 else "alternar os sons"
            self.text(f"Use ← e → para {hint}.", 1038, 628, 20, DIM, centered=True)
            return
        if app.tab == 4:
            self.dashboard(app)
            return
        if app.tab == 7:
            self.compatibility(app)
            return
        if app.tab == 2:
            self.text("REDE ATIVA", 770, 243, 17, self.accent, True)
            self.text(app.network, 770, 284, 25, bold=True, limit=586)
            self.text("CONTROLES", 770, 376, 17, self.accent, True)
            self.text(f"Conectados   /   {len(app.pads)}", 770, 421, 25, bold=True)
            self.text("Pressione ← ou → para ajustar o volume.", 770, 535, 21, DIM)
            self.text("Os outros ajustes abrem no desktop.", 770, 579, 21, DIM)
            return
        if app.tab == 3:
            self.text(f"ROBOJON ENTERTAINMENT SYSTEM   /   {__version__}", 770, 243, 17, self.accent, True)
            self.text("Debian 13   /   Live" if app.live else platform.freedesktop_os_release().get("PRETTY_NAME", "Linux"),
                      770, 287, 26, bold=True, limit=588)
            self.text(f"Linux {platform.release()}", 770, 338, 20, DIM, limit=588)
            self.text("ARMAZENAMENTO", 770, 422, 17, self.accent, True)
            self.text(app.storage, 770, 467, 25, bold=True)
            if app.live:
                self.text("Na sessão live, os dados são temporários.", 770, 554, 21, DIM)
            self.text("Super + Espaço reabre o Robojon.", 770, 596, 21, DIM)
            return
        self.text("ESTE COMPUTADOR", 770, 243, 17, self.accent, True)
        self.text(app.hw.cpu, 770, 282, 22, bold=True, limit=596)
        self.text(f"{app.hw.threads} CPUs lógicas   /   {app.hw.ram_gib:.1f} GiB de RAM",
                  770, 319, 20, DIM)
        for i, gpu in enumerate(app.hw.gpus[:2]):
            self.text(gpu.name, 770, 368 + 62*i, 19, bold=True, limit=589)
            self.text(gpu.driver or "Driver não detectado", 770, 393 + 62*i, 17, DIM)
        if not app.hw.gpus:
            self.text("GPU não detectada", 770, 370)
        fps = rt.FPS[rt.effective_profile(app.settings, app.hw)]
        self.text("PRÓXIMA EXECUÇÃO", 770, 516, 17, self.accent, True)
        limit = f"Limite de {fps} FPS" if fps else "Sem limite adicional"
        self.text("Iniciar sem extras" if app.settings.clean else limit, 770, 552, 25, bold=True)
        tools = [t for t, binary in (("GameMode", "gamemoderun"), ("MangoHud", "mangohud"),
                                    ("Gamescope", "gamescope")) if rt.which_tool(binary)]
        status = "Ajustável em Compatibilidade" if app.settings.clean else "   /   ".join(tools)
        self.text(status or "Sem ferramentas de desempenho", 770, 595, 19, DIM)
        self.text("Opção de inicialização na Steam nativa", 770, 648, 18, DIM)
        self.text("robojon-run %command%", 770, 679, 20, self.accent, True)

    def draw(self, app):
        self.accent = PALETTES[app.settings.theme][1]
        self.hits.clear()
        game = app.games[app.index]
        self.canvas.blit(self.backdrop(game if not app.tab else None), (0, 0))
        if app.tab:
            tint = pg.Surface(SIZE, pg.SRCALPHA)
            tint.fill((4, 9, 28, 209))
            self.canvas.blit(tint, (0, 0))
            if app.tab == 6:
                self.desktop(app)
            elif app.tab == 8:
                self.documents(app)
            else:
                self.system(app)
        else:
            self.library(app)
        self.header(app)
        if app.pads:
            select, back, fav, switch = ("×", "○", "□", "R1") if app.playstation else ("A", "B", "X", "RB")
        else:
            select, back, fav, switch = "Enter", "Esc", "F", "Tab"
        if app.message:
            self.text(app.message, 80, 760, 18, self.accent, limit=1280)
            return self.canvas
        if app.tab == 6:
            docs_key = ("L3" if app.playstation else "LS") if app.pads else "O"
            commands = [(select, "Abrir"), (docs_key, "Documentos"), (fav, "Ver janelas"),
                        (switch, "Jogos"), (back, "Voltar")]
        elif app.tab == 8:
            commands = [(select, "Abrir"), ("← →", "Trocar coluna"), (back, "Apps")]
        elif app.tab == 4:
            commands = [(select, "Selecionar"), (switch, "Apps"), (back, "Jogos")]
        elif app.tab:
            commands = [(select, "Confirmar" if app.confirm else "Selecionar"),
                        (back, "Cancelar" if app.confirm else "Voltar")]
        else:
            commands = [("← →", "Jogos"), (select, "Abrir"), (fav, "Favoritar"), (switch, "Sistema")]
        x = 80
        for key, name in commands:
            width = max(31, font(16, True).size(key)[0] + 17)
            rect = pg.Rect(x, 755, width, 31)
            pg.draw.rect(self.canvas, (36, 49, 82), rect, border_radius=15 if len(key)==1 else 8)
            self.text(key, x+(width-font(16, True).size(key)[0])//2, 761, 16, self.accent, True)
            x = self.text(name, rect.right+10, 759, 18, DIM).right+34
        return self.canvas
