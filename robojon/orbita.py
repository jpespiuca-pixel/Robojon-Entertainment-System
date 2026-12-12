"""Órbita — arcade local do Robojon Entertainment System."""

import argparse
from array import array
from collections import deque
from functools import lru_cache
from math import cos, pi, sin
from random import Random, choice, random

import pygame as pg

try:
    from pygame._sdl2 import controller
except ImportError:
    controller = None

SIZE = (960, 540)
CENTER = (649, 270)
INNER, OUTER = 145, 205
CYAN, GOLD, RED = (87, 243, 252), (255, 209, 83), (255, 93, 115)
WHITE, MUTED = (244, 248, 255), (154, 174, 213)


def point(angle, radius):
    return round(CENTER[0] + radius * cos(angle)), round(CENTER[1] + radius * sin(angle))


class Flight:
    """Each gate has an unwrapped angle, one obstacle and one safe path."""

    def __init__(self):
        self.angle = -pi / 2
        self.radius = self.target = OUTER
        self.gates = deque()
        self.score = self.passed = 0
        self.crashed = False
        self.trail = deque(maxlen=32)
        for i, lane in enumerate((INNER, OUTER, INNER, INNER, OUTER), 1):
            self.gates.append((self.angle + i * 1.05, lane, i % 2 == 1))

    def switch(self):
        self.target = INNER if self.target == OUTER else OUTER

    def advance(self, dt):
        if self.crashed:
            return None
        self.trail.append(point(self.angle, self.radius))
        self.angle += dt * min(2.65, 1.15 + self.passed * 0.03)
        step = 540 * dt
        self.radius += max(-step, min(step, self.target - self.radius))
        angle, blocked, crystal = self.gates[0]
        if self.angle < angle:
            return None
        if abs(self.radius - blocked) <= 28:
            self.crashed = True
            return "crash"
        self.gates.popleft()
        self.gates.append((angle + 5.25, choice((INNER, OUTER)), random() < 0.5))
        self.passed += 1
        self.score += 1
        if crystal and abs(self.radius - (INNER + OUTER - blocked)) < 20:
            self.score += 5
            return "gem"
        return None


@lru_cache(maxsize=64)
def label(text, size, color=WHITE, italic=False):
    font = pg.font.Font(pg.font.match_font("dejavusans", bold=True, italic=italic), size)
    return font.render(text, True, color)


def background():
    """Static sky and planet, drawn once in software."""
    sky = pg.Surface(SIZE)
    sky.fill((6, 10, 32))
    for r in range(550, 0, -2):
        t = (1 - r / 550) ** 2
        pg.draw.circle(sky, (6 + 48*t, 10 + 55*t, 32 + 119*t), CENTER, r)
    stars = Random(72)
    for _ in range(760):
        x, y = stars.randrange(960), stars.randrange(540)
        c = stars.randrange(42, 191)
        if x < 370:
            c //= 3
        sky.set_at((x, y), (c, c, c + 47))
        if c > 186:
            pg.draw.line(sky, MUTED, (x-2, y), (x+2, y))
            pg.draw.line(sky, MUTED, (x, y-2), (x, y+2))

    for r in (INNER, OUTER):
        pg.draw.circle(sky, (77, 114, 168), CENTER, r, 1)
        for i in range(96):
            pg.draw.line(sky, (107, 171, 213), point(i*pi/48, r-1), point(i*pi/48, r+1))
    for i in range(48):
        pg.draw.line(sky, (59, 83, 145), point(i*pi/24, 222), point(i*pi/24, 226))
    for r in range(125, 101, -1):
        pg.draw.circle(sky, (34, 44 + (125-r), 106 + 3*(125-r)), CENTER, r)
    # Sunlit, banded sphere with an atmospheric rim.
    for y in range(-102, 103):
        for x in range(-102, 103):
            z2 = 102**2 - x*x - y*y
            if z2 < 0:
                continue
            z = z2 ** 0.5
            light = max(0, (-0.55*x - 0.82*y + 0.22*z) / 102)
            lat = y + 0.35*x + 0.22*z
            band = 0.78 + 0.14*sin(lat/6) + 0.08*sin(lat/2.8)
            glow = light * (1 - z/102) ** 2
            c = (24 + 64*light*band, 19 + 66*light*band + 148*glow, 68 + 163*light*band + 40*glow)
            sky.set_at((CENTER[0]+x, CENTER[1]+y), tuple(min(255, int(v)) for v in c))
    pg.draw.arc(sky, CYAN, (546, 167, 206, 206), 1.62, 2.8, 2)
    return sky


def satellite(screen, x, y):
    pg.draw.circle(screen, (63, 26, 63), (x, y), 12)
    pg.draw.circle(screen, RED, (x, y), 12, 2)
    for dx in (-5, 5):
        pg.draw.line(screen, RED, (x+dx, y-5), (x-dx, y+5), 3)


def gem(screen, x, y):
    pg.draw.polygon(screen, GOLD, [(x, y-11), (x+8, y), (x, y+11), (x-8, y)])
    pg.draw.line(screen, WHITE, (x, y-7), (x, y+3), 2)


def render(screen, sky, flight, state, best):
    screen.blit(sky, (0, 0))
    for angle, blocked, crystal in flight.gates:
        satellite(screen, *point(angle, blocked))
        if crystal:
            gem(screen, *point(angle, INNER + OUTER - blocked))
    for i, pos in enumerate(flight.trail):
        t = (i + 1) / len(flight.trail)
        pg.draw.circle(screen, (48, 80 + 144*t, 150 + 100*t), pos, 1 + int(t*4))
    x, y = point(flight.angle, flight.radius)
    ship = [(19, 0), (-11, -11), (-6, 0), (-11, 11)]
    a = flight.angle + pi/2
    pg.draw.polygon(screen, RED if flight.crashed else WHITE,
                    [(x + u*cos(a) - v*sin(a), y + u*sin(a) + v*cos(a)) for u, v in ship])
    pg.draw.circle(screen, CYAN, (x, y), 4)

    screen.blit(label("R O B O J O N    /    A R C A D E", 13, CYAN), (55, 59))
    screen.blit(label("ÓRBITA", 70, WHITE, True), (47, 76))
    pg.draw.line(screen, (43, 66, 112), (55, 177), (345, 177))
    if state == "menu":
        satellite(screen, 68, 224)
        screen.blit(label("Desvie dos satélites", 19), (95, 212))
        gem(screen, 68, 266)
        screen.blit(label("Colete cristais  +5", 19), (95, 254))
        screen.blit(label("Aperte de novo para trocar de órbita", 14, MUTED), (55, 318))
    else:
        screen.blit(label("PONTOS", 13, MUTED), (55, 204))
        screen.blit(label(f"{flight.score:04}", 46), (53, 221))
        screen.blit(label("RECORDE", 13, MUTED), (218, 204))
        screen.blit(label(f"{best:04}", 46, GOLD), (216, 221))

    title, action = {
        "menu": ("", "Jogar"),
        "running": ("", "Trocar de órbita"),
        "paused": ("Em pausa", "Continuar"),
        "end": ("Fim de jogo", "Tentar de novo"),
    }[state]
    if title:
        screen.blit(label(title, 22, RED if flight.crashed else CYAN), (55, 308))
    pg.draw.rect(screen, CYAN, (55, 354, 299, 52), border_radius=13)
    screen.blit(label("ESPAÇO / A", 15, (15, 56, 89)), (70, 371))
    screen.blit(label(action, 17, (6, 10, 32)), (179, 369))
    screen.blit(label("P / Start   Pausa        Esc / B   Sair", 15, MUTED), (55, 457))


def sounds():
    if pg.mixer.get_init() != (22050, -16, 1):
        return {}
    effects = {}
    for name, hz, length in (("switch", 480, 1300), ("gem", 880, 3200), ("crash", 110, 6600)):
        data = array("h", (int(5600 * (1-i/length) * sin(i*2*pi*hz / 22050))
                           for i in range(length)))
        effects[name] = pg.mixer.Sound(buffer=data)
    return effects


def controls(event, pads):
    if event.type == pg.JOYDEVICEADDED:
        index = event.device_index
        try:
            stick = pg.joystick.Joystick(index)
            mapped = controller and controller.is_controller(index)
            pads[stick.get_instance_id()] = controller.Controller(index) if mapped else stick
        except pg.error:
            # The controller may have disconnected before this event was handled.
            return None
    elif event.type == pg.JOYDEVICEREMOVED:
        pads.pop(event.instance_id, None)
    elif event.type == pg.JOYBUTTONDOWN:
        if not isinstance(pads.get(event.instance_id), pg.joystick.JoystickType):
            return None  # mapped devices also emit CONTROLLERBUTTONDOWN
        return {0: "switch", 1: "exit", 6: "exit", 7: "pause"}.get(event.button)
    elif event.type == pg.CONTROLLERBUTTONDOWN:
        return {pg.CONTROLLER_BUTTON_A: "switch", pg.CONTROLLER_BUTTON_B: "exit",
                pg.CONTROLLER_BUTTON_START: "pause", pg.CONTROLLER_BUTTON_BACK: "exit"}.get(event.button)
    elif event.type == pg.KEYDOWN:
        return {pg.K_ESCAPE: "exit", pg.K_SPACE: "switch", pg.K_RETURN: "switch",
                pg.K_p: "pause"}.get(event.key)
    elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
        return "switch"
    elif event.type == pg.QUIT:
        return "exit"


def main(windowed=False):
    pg.mixer.pre_init(22050, -16, 1, 512)
    pg.init()
    if controller:
        controller.init()
    pg.display.set_caption("Órbita · Robojon Entertainment System")
    display = pg.display.set_mode(SIZE) if windowed else pg.display.set_mode((0, 0), pg.FULLSCREEN)
    pg.mouse.set_visible(False)
    screen = pg.Surface(SIZE).convert(display)
    frame = screen.get_rect().fit(display.get_rect())
    target = display.subsurface(frame)
    sky, audio = background(), sounds()
    pads = {}
    clock, flight = pg.time.Clock(), Flight()
    state, best = "menu", 0
    dirty = True
    while True:
        dt = min(0.05, clock.tick(60 if state == "running" else 30) / 1000)
        for event in pg.event.get():
            action = controls(event, pads)
            if action or event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWEXPOSED):
                dirty = True
            if action == "exit":
                return
            if event.type == pg.WINDOWFOCUSLOST and state == "running":
                state = "paused"
            if action == "pause" and state in ("running", "paused"):
                state = "paused" if state == "running" else "running"
            if action == "switch":
                if state == "running":
                    flight.switch()
                    if "switch" in audio:
                        audio["switch"].play()
                else:
                    if state != "paused":
                        flight = Flight()
                    state = "running"
        if state == "running":
            dirty = True
            sound = flight.advance(dt)
            if sound in audio:
                audio[sound].play()
            best = max(flight.score, best)
            if flight.crashed:
                state = "end"
        if dirty:
            render(screen, sky, flight, state, best)
            pg.transform.scale(screen, frame.size, target)
            pg.display.flip()
            dirty = False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windowed", action="store_true")
    try:
        main(parser.parse_args().windowed)
    finally:
        pg.quit()
