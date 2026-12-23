"""Play the last shot through the same event path as a normal mission."""

from collections import defaultdict
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import pygame
from gorf_game import GorfArcadeApp, GamePhase, GorfROM
from warp_flight import Attacker, FIGHTER


def last_target(app, number):
    player = app.session.current_player
    player.mission = number
    player.mission_counter = number - 1
    app.session.phase = GamePhase.PLAYING
    app.start_mission_instance()
    m = app.current_mission
    m.rng.seed(5)
    if number == 2:
        target = m.teams[0][4]
        for enemy in m.enemies:
            enemy.alive = enemy is target
        for anchor in m.anchors:
            anchor.wait = 100
    if number == 3:
        m.age = 200
        m.launch_wait = 100
        target = m.aliens[19]
        for enemy in m.aliens.values():
            enemy.alive = enemy is target
        target.settle(m.home(target))
    if number == 4:
        m.remaining = 0
        m.attacker = target = Attacker(5, True, FIGHTER)
        for _ in range(80):
            target.step(1)
        m.fire_wait = 100
    _, rect = m.sprite(target)
    m.fire_quark_laser()
    m.laser.x, m.laser.y = rect.centerx, rect.centery + 4


class Departures(unittest.TestCase):
    def test_final_shot(self):
        for number, ticks in [(2, 90), (3, 82), (4, 92)]:
            with self.subTest(number=number):
                app = GorfArcadeApp(GorfROM())
                keys = defaultdict(int)
                last_target(app, number)
                m = app.current_mission
                app.sfx.effect = Mock()
                app.sfx.enter = Mock()
                app.update(keys)
                self.assertEqual(m.enemies_left, 0)
                self.assertGreater(app.session.current_player.score, 0)
                if number == 4:
                    delay = m.launch_wait
                    self.assertGreaterEqual(delay, 16)
                    for _ in range(delay):
                        app.update(keys)
                self.assertEqual(app.session.phase, GamePhase.MISSION_CLEAR)
                app.sfx.effect.assert_called_with("takeoff")
                self.assertEqual(app.session.phase_timer, ticks)
                self.assertTrue(m.explosions)
                app.sfx.stop_effects = Mock()
                for n in range(1, ticks):
                    app.update(keys)
                    if n == 48:
                        screen = pygame.Surface((204, 320))
                        app.render(screen)
                        self.assertTrue(any(pygame.image.tobytes(screen, "RGB")))
                self.assertFalse(m.explosions)
                app.sfx.stop_effects.assert_not_called()
                app.sfx.enter.assert_not_called()
                app.render(screen)
                self.assertFalse(any(pygame.image.tobytes(screen, "RGB")))
                app.update(keys)
                app.sfx.stop_effects.assert_called_once()
                app.sfx.enter.assert_called_once_with(number + 1, False)
                self.assertEqual(app.session.phase, GamePhase.PLAYING)
