"""Formation masks, attack records, shot clocks and a full cabinet play."""

from collections import Counter, defaultdict
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game"))

import pygame
from gorf_game import GamePhase, GorfArcadeApp
from mission3_galaxians import GalaxiansMission, Shot
from rom_loader import GorfROM


class GalaxianTests(unittest.TestCase):
    def setUp(self):
        self.m = GalaxiansMission(GorfROM())
        self.m.rng.seed(9)

    def assemble(self):
        self.m.launch_wait = 500
        for _ in range(190):
            self.m.update(0, 0)
        self.assertTrue(self.m.ready)

    def test_arrival(self):
        m = self.m
        self.assertEqual(
            Counter(a.row for a in m.aliens.values()), {1: 8, 2: 8, 3: 6, 4: 2}
        )
        for _ in range(75):
            m.update(0, 0)
        visible = [a for a in m.aliens.values() if a.visible]
        self.assertEqual(
            [m.sprite(a)[1].topleft for a in visible],
            [(x, 104) for x in range(2, 115, 16)],
        )
        self.assertEqual(sum(m.masks[a.image, a.mirror].count() for a in visible), 368)
        self.assemble()
        self.assertEqual({a.slot for a in m.aliens.values() if a.row == 4}, {20, 44})
        self.assertEqual(
            {m.sprite(a)[1].y for a in m.aliens.values()}, {52, 72, 88, 104}
        )

    def test_traversal(self):
        self.assemble()
        m = self.m
        m.cursor = m.credit = 0
        m.origin = 66
        for _ in range(20):
            m.march()
        self.assertEqual((m.origin, m.direction), (66, -2))
        for _ in range(20):
            m.march()
        self.assertEqual(m.origin, 64)
        for a in m.aliens.values():
            if a.column == 0:
                a.alive = False
        m.origin = 0
        m.cursor = m.credit = 0
        for _ in range(19):
            m.march()
        self.assertEqual(m.origin, -2)

    def test_group_offsets_and_launch_gate(self):
        self.assemble()
        m = self.m
        m.origin = 0
        m.try_launch(12)
        self.assertTrue(m.ready)
        m.origin = 32
        for a in m.aliens.values():
            a.settle(m.home(a))
        m.try_launch(12)
        group = [a for a in m.aliens.values() if a.mode == "attack"]
        self.assertEqual(
            [(a.slot, a.offset) for a in group], [(11, -16), (19, 0), (20, 0)]
        )
        self.assertIn(m.launch_wait, range(104, 232))
        for _ in range(53):
            for a in group:
                a.step(m)
        self.assertEqual(len(m.shots), 3)
        self.assertEqual(group[1].side - group[0].side, 4096)
        self.assertEqual(group[0].depth, group[1].depth)
        self.assertEqual(group[2].depth - group[1].depth, 1024)

    def test_edge_and_fire_clock(self):
        self.assemble()
        m = self.m
        m.origin = 24
        m.try_launch(3)
        self.assertTrue(m.ready)
        m.origin = 32
        a = m.aliens[1]
        a.settle(32)
        m.try_launch(3)
        for _ in range(52):
            a.step(m)
        self.assertEqual(
            (a.vd, a.vx, a.depth, a.side), (-92, -64, 0x3400 - 806, 0x2000 - 6976)
        )
        self.assertEqual(len(m.shots), 0)
        a.step(m)
        self.assertEqual(len(m.shots), 1)
        for _ in range(18):
            a.step(m)
        self.assertEqual(len(m.shots), 2)
        shot = Shot(45, 32, 1)
        start = shot.rect.topleft
        shot.step()
        self.assertEqual(shot.rect.topleft, (45, start[1] + 2))
        shot.step()
        self.assertEqual(shot.rect.topleft, (46, start[1] + 4))

    def test_score_depends_on_flight(self):
        m = self.m
        self.assemble()
        total = 0
        for slot, expected in ((1, 50), (9, 60), (18, 80), (27, 100), (44, 300)):
            a = m.aliens[slot]
            if expected != 50:
                a.launch(1)
            _, r = m.sprite(a)
            m.fire_quark_laser()
            m.laser.x, m.laser.y = r.center
            points, hit = m.collisions()
            self.assertFalse(hit)
            self.assertEqual(points, expected)
            self.assertFalse(a.alive)
            total += points
        self.assertEqual(total, 590)

    def test_scarce_fleet_reenters_then_reforms(self):
        m = self.m
        self.assemble()
        a = m.aliens[9]
        for other in m.aliens.values():
            other.alive = other is a
        m.hardness = 1
        a.launch(1)
        a.leave(m)
        for _ in range(3):
            a.step(m)
        self.assertEqual(a.mode, "attack")
        self.assertTrue(a.free)
        self.assertEqual(a.vd, -77)
        m.player_alive = False
        for _ in range(300):
            a.step(m)
        self.assertTrue(m.ready)
        self.assertEqual(a.side, m.home(a) << 8)

    def test_player_limits_and_death(self):
        app = self.start()
        m = app.current_mission
        m.launch_wait = 1000
        for _ in range(200):
            m.update(0, -1)
        self.assertEqual(m.depth, 0x1700)
        m.aliens[1].alive = False
        m.shots.append(Shot(m.player_x, m.depth // 256 + 2, 0))
        app.update(defaultdict(int))
        self.assertEqual(app.session.phase, GamePhase.PLAYER_DYING)
        for _ in range(144):
            app.update(defaultdict(int))
        self.assertIs(app.current_mission, m)
        self.assertEqual((m.enemies_left, app.session.current_player.lives), (23, 2))
        self.assertTrue(m.player_alive)

    def start(self):
        app = GorfArcadeApp(GorfROM())
        app.handle_keydown(pygame.K_5)
        app.handle_keydown(pygame.K_1)
        for _ in range(2):
            while app.session.phase != GamePhase.PLAYING:
                app.update(defaultdict(int))
            app.handle_keydown(pygame.K_F6)
        while app.session.phase != GamePhase.PLAYING:
            app.update(defaultdict(int))
        self.assertIsInstance(app.current_mission, GalaxiansMission)
        app.current_mission.rng.seed(9)
        return app

    def test_clear_by_controls(self):
        app = self.start()
        app.infinite_lives = True
        m = app.current_mission
        for _ in range(6000):
            if app.current_mission is not m:
                break
            keys = defaultdict(int)
            targets = []
            for a in m.aliens.values():
                if a.visible:
                    r = m.sprite(a)[1]
                    x = r.centerx
                    if a.mode == "rack":
                        flight = max(0, (m.player_y - r.centery - 23) // 4)
                        x += m.direction * flight * 1.2 / m.enemies_left
                    dx = round(x) - m.player_x - 1
                    targets.append((abs(dx), dx))
            if targets:
                distance, dx = min(targets)
                if dx:
                    keys[pygame.K_RIGHT if dx > 0 else pygame.K_LEFT] = 1
                if not m.laser and distance <= 2:
                    app.handle_keydown(pygame.K_SPACE)
            app.update(keys)
        self.assertEqual(m.enemies_left, 0)
        self.assertEqual(app.session.current_player.mission, 4)
        self.assertGreaterEqual(app.session.current_player.score, 1200)
