import unittest

import pygame as pg

from robojon.orbita import Flight, controls


class TestOrbita(unittest.TestCase):
    def test_crystal_then_crash(self):
        flight = Flight()
        effects = [flight.advance(1 / 60) for _ in range(120)]
        self.assertEqual([effect for effect in effects if effect], ["gem", "crash"])
        self.assertTrue(flight.crashed)
        self.assertEqual(flight.score, 6)

    def test_both_orbits_remain_reachable_at_maximum_speed(self):
        flight = Flight()
        for _ in range(1200):
            _, blocked, _ = flight.gates[0]
            if flight.target == blocked:
                flight.switch()
            flight.advance(1 / 20)
        self.assertFalse(flight.crashed)
        self.assertGreater(flight.passed, 100)
        self.assertEqual(len(flight.gates), 5)

    def test_gamepad_and_keyboard_actions(self):
        for key, button, expected in (
            (pg.K_SPACE, pg.CONTROLLER_BUTTON_A, "switch"),
            (pg.K_p, pg.CONTROLLER_BUTTON_START, "pause"),
            (pg.K_ESCAPE, pg.CONTROLLER_BUTTON_BACK, "exit"),
            (pg.K_ESCAPE, pg.CONTROLLER_BUTTON_B, "exit"),
        ):
            self.assertEqual(controls(pg.event.Event(pg.KEYDOWN, key=key), {}), expected)
            event = pg.event.Event(pg.CONTROLLERBUTTONDOWN, button=button)
            self.assertEqual(controls(event, {}), expected)
