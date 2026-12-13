"""Interface de sofá. Renderiza novamente só ao navegar ou mudar o relógio."""

from datetime import datetime
from functools import lru_cache
from pathlib import Path
import platform

import pygame as pg

from . import runtime as rt
from . import __version__, artwork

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
TABS = ("Jogos", "Desempenho", "Dispositivos", "Energia e manutenção", "Sistema", "Personalizar")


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

    def text(self, text, x, y, size=21, color=WHITE, bold=False, limit=1300, right=False):
        face = font(size, bold)
        text = text.replace("\0", "").replace("\n", " ")[:150]
        while len(text) > 1 and face.size(text)[0] > limit:
            text = text[:-2] + "…"
        glyphs = face.render(text, True, color)
        return self.canvas.blit(glyphs, (x - glyphs.get_width() if right else x, y))

    def header(self, app):
        c = self.canvas
        # Símbolo compartilhado entre sessão, painel e área de trabalho.
        c.blit(self.mark, (69, 24))
        self.text("ROBOJON", 150, 45, 27, WHITE, True)
        for i, name in enumerate(("Jogos", "Sistema")):
            rect = self.text(name, (356, 484)[i], 48, 22, WHITE if bool(app.tab) == i else DIM, True)
            if bool(app.tab) == i:
                pg.draw.rect(c, self.accent, (rect.x, 86, rect.w, 4), border_radius=2)
            self.hits.append((rect.inflate(44, 38), ("tab", 4 if i else 0)))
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

    def system(self, app):
        if app.tab != 4:
            back = self.text("‹", 80, 132, 56, self.accent)
            self.hits.append((back.inflate(42, 22), ("back", None)))
        self.text(TABS[app.tab], 79 if app.tab == 4 else 125, 142, 46, bold=True)
        labels = {"look": "Personalizar", "theme": "Cor de destaque",
                  "sounds": "Sons do menu", "terminal": "Terminal", "performance": "Desempenho", "devices": "Dispositivos",
                  "power": "Energia e manutenção", "profile": "Perfil de desempenho", "hud": "Métricas do MangoHud",
                  "scaling": "Ampliação FSR", "refresh": "Atualizar biblioteca",
                  "install": "Instalar no disco…", "desktop": "Área de trabalho",
                  "volume": "Volume", "network": "Conexões de rede", "bluetooth": "Bluetooth",
                  "display": "Tela e resolução", "audio": "Dispositivos de áudio",
                  "update": "Atualizar pacotes…", "shutdown": "Desligar", "reboot": "Reiniciar",
                  "suspend": "Suspender"}
        toggle = {False: "Desligado", True: "Ligado"}
        values = {"theme": PALETTES[app.settings.theme][0], "sounds": toggle[app.settings.sounds],
                  "profile": PROFILES[app.settings.profile], "hud": toggle[app.settings.hud],
                  "scaling": toggle[app.settings.scaling]}
        values["volume"] = f"−    {app.volume}%    +" if app.volume is not None else "Indisponível"
        for i, key in enumerate(app.options):
            row = pg.Rect(80, 225 + i*73, 621, 61)
            active = i == app.row
            pg.draw.rect(self.canvas, WHITE if active else (29, 39, 72), row, border_radius=15)
            self.text(labels[key], row.x + 19, row.y + 18, 21, DARK if active else WHITE, True)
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
            self.canvas.blit(self.mascot, (909, 205))
            self.text("ROBOJON", 946, 460, 32, self.accent, True)
            for i, (_, color) in enumerate(PALETTES.values()):
                point = (931 + 71*i, 561)
                pg.draw.circle(self.canvas, color, point, 20)
                if self.accent == color:
                    pg.draw.circle(self.canvas, WHITE, point, 27, 2)
                self.hits.append((pg.Rect(point[0]-28, point[1]-28, 56, 56), ("palette", i)))
            self.text("Use ← e → para mudar a cor.", 875, 628, 20, DIM)
            return
        if app.tab == 4:
            summary = {
                "performance": ("Perfil " + PROFILES[app.settings.profile].lower(), "Ajuste a taxa de quadros e as métricas."),
                "look": ("Seu Robojon", "Escolha a cor e os sons do menu."),
                "devices": ("Conexões e acessórios", "Som, tela, rede e Bluetooth."),
                "refresh": ("Biblioteca", "Procure jogos instalados e atalhos locais."),
                "terminal": ("Terminal", "Atalho de teclado   /   Ctrl + Alt + T"),
                "desktop": ("Área de trabalho", "Abra o Robojon de novo pelo menu Jogos."),
                "power": ("Sessão live" if app.live else "Sistema", "Gerencie o sistema e a energia."),
            }
            title, detail = summary[app.options[app.row]]
            self.text(title, 770, 254, 28, bold=True)
            self.text(detail, 770, 314, 20, DIM)
            self.canvas.blit(self.mascot, (890, 390))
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
            self.text("Abra o Robojon pelo menu Jogos do desktop.", 770, 596, 21, DIM)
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
        self.text(f"Limite de {fps} FPS" if fps else "Sem limite adicional", 770, 552, 25, bold=True)
        tools = [t for t, binary in (("GameMode", "gamemoderun"), ("MangoHud", "mangohud"),
                                    ("Gamescope", "gamescope")) if rt.which_tool(binary)]
        self.text("   /   ".join(tools) or "Sem ferramentas de desempenho", 770, 595, 19, DIM)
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
            self.system(app)
        else:
            self.library(app)
        self.header(app)
        if app.pads:
            select, back, fav, switch = ("×", "○", "□", "R1") if app.playstation else ("A", "B", "X", "RB")
        else:
            select, back, fav, switch = "Enter", "Esc", "F", "Tab"
        if app.message:
            self.text(app.message, 80, 760, 18, self.accent)
            return self.canvas
        if app.tab:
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
