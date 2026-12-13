"""Sinais breves de navegação. O áudio é opcional e só abre ao ativar."""

from array import array
import math

import pygame as pg

NOTES = {"move": (740,), "back": (523, 392), "select": (659, 988),
         "hello": (392, 659, 988)}


def synth(notes, rate):
    samples = array("h")
    duration = .034 if len(notes) == 1 else .072
    for note in notes:
        for i in range(round(duration * rate)):
            t = i / rate
            gain = min(t * 300, 1) * (1 - t / duration) ** 2
            samples.append(int(4400 * math.sin(2*math.pi*note*t) * gain))
    return samples


class Chimes:
    def __init__(self):
        self.samples = {}

    def play(self, name):
        if not pg.mixer:
            return
        try:
            if not self.samples:
                pg.mixer.init(22050, -16, 1, 512)
                self.samples = {key: pg.mixer.Sound(buffer=synth(notes, 22050))
                                for key, notes in NOTES.items()}
            self.samples[name].play()
        except (pg.error, NotImplementedError):
            self.samples.clear()

    def close(self):
        if self.samples:
            self.samples.clear()
            pg.mixer.quit()
