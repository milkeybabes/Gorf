"""Space Warp checks, including vector samples from the supplied program."""

import sys
import unittest
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))
import pygame
from gorf_game import GorfArcadeApp, GamePhase
from mission4_warp import SpaceWarpMission, COUNTER
from rom_loader import GorfROM
from video import SPACE
from warp_flight import Attacker, FIGHTER, Missile
from warp_rays import Ray


class WarpTests(unittest.TestCase):
    def setUp(self):
        self.m = SpaceWarpMission(GorfROM())
        self.m.rng.seed(7)

    def test_mirrored_profile_five(self):
        ship = Attacker(5, True, FIGHTER)
        samples = {
            1: (0x30A2, 0x5DA9),
            2: (0x3096, 0x5DBF),
            3: (0x308A, 0x5DD6),
            34: (0x2FB7, 0x6419),
            109: (0x3584, 0x704B),
            199: (0x2D5D, 0x4365),
            284: (0x3249, 0xA48E),
        }
        for n in range(285):
            self.assertTrue(ship.step(1))
            if n in samples:
                self.assertEqual((ship.depth, ship.side), samples[n])

    def test_aim_latched(self):
        a = Attacker(5, True, FIGHTER)
        for _ in range(35):
            a.step(1)
        s = Missile.aim(a, self.m)
        self.assertEqual((s.depth, s.vd, s.side, s.vx), (0x2FB4, -157, 0x6404, -49))
        for _ in range(68):
            self.m.move(1, 0)
            s.step()
        self.assertEqual((s.depth, s.side), (0x600, 0x5700))

    def test_ring_and_rank(self):
        for rank, count in ((0, 12), (1, 16)):
            m = SpaceWarpMission(GorfROM(), rank)
            screen = pygame.Surface((204, 320))
            m.render(screen)
            self.assertEqual(
                sum(screen.get_at(p)[:3] == SPACE[2] for p in COUNTER), count
            )
            for _ in range(64):
                m.update(0, 0)
            self.assertEqual(m.remaining, count - 1)
            self.assertEqual(m.enemies_left, count)
            self.assertIsNone(m.attacker.image)
            m.update(0, 0)
            self.assertIsNotNone(m.attacker.image)

    def test_all_paths_exit(self):
        for i in range(8):
            for mirror in (True, False):
                ship = Attacker(i, mirror, FIGHTER)
                self.assertFalse(all(ship.step(1) for _ in range(500)))

    def test_ray_erases_itself(self):
        for q in range(4):
            for i in range(64):
                ray = Ray(q, i, 255)
                pixels = set()
                while ray.step(pixels):
                    pass
                self.assertFalse(pixels)

    def test_hit_scores_once(self):
        m = self.m
        m.launch()
        m.attacker.step(1)
        key, r = m.sprite(m.attacker)
        x, y = m.masks[key].outline()[0]
        m.fire_quark_laser()
        m.laser.x, m.laser.y = r.x + x, r.y + y
        self.assertEqual(m.collisions(), (100, False))
        self.assertEqual(m.collisions(), (0, False))
        self.assertEqual(m.enemies_left, 11)

    def test_idle_play_through_deaths_and_exit(self):
        app = GorfArcadeApp(GorfROM())
        app.infinite_lives = True
        app.handle_keydown(pygame.K_5)
        app.handle_keydown(pygame.K_1)
        p = app.session.current_player
        p.mission = 3
        app.start_mission_instance()
        app.trigger_mission_clear()
        keys = defaultdict(int)
        for _ in range(app.session.phase_timer):
            app.update(keys)
        m = app.current_mission
        self.assertIsInstance(m, SpaceWarpMission)
        m.rng.seed(4)
        deaths = 0
        for _ in range(7000):
            alive = m.player_alive
            app.update(keys)
            if alive and not m.player_alive:
                deaths += 1
            if app.current_mission is not m:
                break
        self.assertGreater(deaths, 0)
        self.assertEqual(m.enemies_left, 0)
        self.assertEqual(p.mission, 5)
        self.assertIsNot(app.current_mission, m)
        self.assertEqual(app.session.phase, GamePhase.PLAYING)
